"""review の SKILL.md の契約テスト。

SKILL.md に書かれた script の呼び方を取り出し、値を埋めて実際に実行し、引数が合うことを確かめる。
文面だけを見る検査は `lint/provisional/lint_review_skill.py` にある。
"""

import json
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.forge.documented_commands import (
    PLUGIN_ROOT,
    CommandRunner,
    documented_lines,
)

SKILL_PATH = PLUGIN_ROOT / "skills" / "review" / "SKILL.md"

OWN = "${CLAUDE_SKILL_DIR}/scripts/"
SHARED = "${CLAUDE_PLUGIN_ROOT}/scripts/review/"

# 本体が呼ぶ script と操作。1 つにつき、呼び方は 1 通りだけ書かれる
EXPECTED = {
    OWN + "resolve_review_backend.py",
    OWN + "analyze_branch_point.py",
    OWN + "review_work.py begin",
    OWN + "resolve_targets.py | " + OWN + "review_work.py put-targets",
    OWN + "review_work.py end",
    OWN + "capture_syntax_baseline.py",
    OWN + "verify_fix_safety.py",
    SHARED + "resident_reviewer.py ensure",
    SHARED + "resident_reviewer.py note",
    SHARED + "resident_reviewer.py changes",
    SHARED + "resident_reviewer.py wait",
    SHARED + "resident_reviewer.py signal",
    SHARED + "resident_reviewer.py finish",
}


def command_key(line):
    """呼び方を、script の置き場と操作の名前で表す。"""
    return " | ".join(
        path + (f" {operation}" if operation else "")
        for path, operation in re.findall(
            r'python3 "([^"]+\.py)"(?: ([a-z][a-z-]*)(?= ))?', line
        )
    )


class ReviewSkillContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = SKILL_PATH.read_text(encoding="utf-8")
        cls.lines = documented_lines(cls.text)
        cls.commands = {command_key(line): line for line in cls.lines}

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.runner = CommandRunner(Path(tmp.name).resolve(), "review")
        self.root = self.runner.root
        (self.root / "a.py").write_text("a = 1\n", encoding="utf-8")
        (self.root / "docs").mkdir()
        (self.root / "docs" / "b.py").write_text("b = 1\n", encoding="utf-8")
        self.git("init", "-b", "main")
        self.git("add", "-A")
        self.git("commit", "-m", "c")
        self.git("checkout", "-b", "feature")
        self.used = set()

    def git(self, *args):
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
        subprocess.run(
            ["git", *identity, *args], cwd=self.root, check=True, capture_output=True
        )

    def call(self, key, values=None, keep=(), expect=0):
        self.used |= {key, *((key, option) for option in keep)}
        code, payload, stderr = self.runner.run(self.commands[key], values, keep)
        self.assertEqual(code, expect, f"{key}: {payload}{stderr}")
        return payload

    def resident(self, operation, values=None, keep=(), expect=0):
        return self.call(
            f"{SHARED}resident_reviewer.py {operation}", values, keep, expect
        )

    def test_documented_scripts_are_exactly_the_expected_ones(self):
        self.assertEqual(set(self.commands), EXPECTED)
        self.assertEqual(len(self.lines), len(EXPECTED), "呼び方が 2 通りある")
        # コードブロックの外に、別の呼び方を書いていない
        self.assertEqual(
            self.text.count("python3 "), sum(x.count("python3 ") for x in self.lines)
        )

    def test_documented_calls_match_the_actual_arguments(self):
        self.check_backend_and_targets()
        self.check_fix_safety()
        self.check_claude()
        self.check_codex()
        work = self.root / ".temp/forge/review/work_session-1"
        self.assertTrue(work.is_dir())
        self.assertEqual(
            self.call(OWN + "review_work.py end"),
            {"removed": True},
        )
        self.assertFalse(work.exists())

        # 書かれている任意の引数を、残らず実行して確かめた
        documented = EXPECTED | {
            (key, option)
            for key, line in self.commands.items()
            for option in re.findall(r"\[(--[a-z-]+)", line)
        }
        self.assertEqual(self.used, documented)

    def check_backend_and_targets(self):
        resolve = OWN + "resolve_review_backend.py"
        self.assertEqual(self.call(resolve)["source"], "default")
        self.assertEqual(
            self.call(resolve, {"name": "codex"}, ("--backend",)),
            {"backend": "codex", "source": "argument"},
        )
        branches = self.call(OWN + "analyze_branch_point.py")
        self.assertEqual(branches["candidates"][0]["branch"], "main")

        begin = OWN + "review_work.py begin"
        work_dir = self.call(begin)["work_dir"]
        self.assertIn("errors", self.call(begin, expect=3))

        put = OWN + "resolve_targets.py | " + OWN + "review_work.py put-targets"
        (self.root / "new.py").write_text("n = 1\n", encoding="utf-8")
        for mode, option, name, value, files in (
            ("diff", None, None, None, ["new.py"]),
            ("branch", "--base-branch", "base", "main", ["new.py"]),
            ("dirs", "--dirs", "d1,d2,...", "docs/", ["docs/b.py"]),
            ("files", "--files", "a,b,...", "a.py,docs/b.py", ["a.py", "docs/b.py"]),
        ):
            with self.subTest(mode=mode):
                values = {"diff|branch|files|dirs": mode}
                if name:
                    values[name] = value
                payload = self.call(put, values, (option,) if option else ())
                self.assertEqual(
                    payload,
                    {
                        "targets_path": str(Path(work_dir) / "targets.json"),
                        "count": len(files),
                    },
                )
                written = json.loads(
                    Path(payload["targets_path"]).read_text(encoding="utf-8")
                )
                self.assertEqual(written, {"files": files})
        # 列挙の失敗は、つないだコマンドの終了コードに表れる
        missing = {"diff|branch|files|dirs": "files", "a,b,...": "missing.py"}
        self.assertIn("errors", self.call(put, missing, ("--files",), expect=1))

    def check_fix_safety(self):
        targets = json.dumps(["a.py"])
        baseline = self.call(
            OWN + "capture_syntax_baseline.py", {"target_files": targets}
        )
        self.assertEqual(list(baseline["files"]), ["a.py"])
        (self.root / "a.py").write_text("a = (\n", encoding="utf-8")
        result = self.call(
            OWN + "verify_fix_safety.py",
            {
                "target_files": targets,
                "modified_files": json.dumps(["a.py", "docs/b.py"]),
                "baseline": json.dumps(baseline),
            },
        )
        self.assertEqual(result["allowlist_violations"], ["docs/b.py"])
        self.assertEqual(list(result["syntax_errors"]), ["a.py"])
        self.assertEqual(result["syntax_unverified"], {})

    def check_claude(self):
        claude = {"backend": "claude"}
        session = self.resident("ensure", {**claude, "model": "model-x"}, ("--model",))
        self.assertFalse(session["continued"])
        (launched,) = [c for c in self.runner.calls("claude") if c[0] == "--bg"]
        self.assertEqual(launched[launched.index("--model") + 1], "model-x")

        self.resident("note", {**claude, "address": "addr-1"}, ("--address",))
        self.assertEqual(self.resident("changes", claude), {"known": False})
        sent = {**claude, "thread": "5", "request": "16"}
        self.resident("note", sent, ("--thread",))
        self.assertTrue(self.resident("changes", claude)["known"])

        for keep in ((), ("--after-approval",)):
            state = self.runner.state("claude")
            state["statuses"] = {session["conversation_id"]: ["busy", "idle"]}
            self.runner.set_state("claude", state)
            self.assertTrue(self.resident("wait", keep=keep)["observed_busy"])

        self.assertTrue(self.resident("finish", claude)["stopped"])

    def check_codex(self):
        codex = {"backend": "codex"}
        self.assertEqual(self.resident("ensure", codex)["conversation_id"], "th-1")
        message = self.root / "signal.txt"
        message.write_text("合図", encoding="utf-8")
        self.resident("signal", {"signal_file": str(message)})
        self.assertEqual(self.runner.calls("codex")[-1][-1], "合図")
        self.resident("finish", codex)


if __name__ == "__main__":
    unittest.main()
