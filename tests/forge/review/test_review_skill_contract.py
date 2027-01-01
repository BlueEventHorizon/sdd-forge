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
PUBLISH = SHARED + "publish_request.py"
EXPECTED = {
    OWN + "resolve_review_backend.py",
    OWN + "resolve_target.py",
    PUBLISH,
    OWN + "capture_syntax_baseline.py",
    OWN + "verify_fix_safety.py",
    SHARED + "resident_reviewer.py ensure",
    SHARED + "resident_reviewer.py wait",
    SHARED + "resident_reviewer.py signal",
    SHARED + "resident_reviewer.py finish",
    SHARED + "body_resolve_findings.py",
    SHARED + "advance_round.py",
    SHARED + "delete_review.py",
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
        self.check_backend_and_target()
        self.check_fix_safety()
        self.check_claude()
        self.check_codex()

        # 書かれている任意の引数を、残らず実行して確かめた
        documented = EXPECTED | {
            (key, option)
            for key, line in self.commands.items()
            for option in re.findall(r"\[(--[a-z-]+)", line)
        }
        self.assertEqual(self.used, documented)

    def check_backend_and_target(self):
        resolve = OWN + "resolve_review_backend.py"
        self.assertEqual(self.call(resolve)["source"], "default")
        self.assertEqual(
            self.call(resolve, {"name": "codex"}, ("--backend",)),
            {"backend": "codex", "source": "argument"},
        )
        (self.root / "a.py").write_text("a = 2\n", encoding="utf-8")
        output = self.root / ".temp/t.txt"
        for values, keep in (
            ({}, ()),
            ({}, ("--diff",)),
            ({"base": "main"}, ("--branch",)),
        ):
            values = {"target_file": str(output), **values}
            told = self.call(OWN + "resolve_target.py", values, keep)["target"]
            self.assertEqual(output.read_text(encoding="utf-8"), told)
        self.assertIn("`main`", told)

    def publish(self, backend, values=(), keep=(), expect=0):
        return self.call(PUBLISH, {"backend": backend, **dict(values)}, keep, expect)

    def write(self, name, value):
        path = self.root / ".temp" / name
        path.parent.mkdir(exist_ok=True)
        text = value if isinstance(value, str) else json.dumps(value)
        path.write_text(text, encoding="utf-8")
        return str(path)

    def reply(self, request, count):
        """常駐レビュアーとして、依頼に書かれたコマンドで結果を渡す。"""
        names = ("problem", "scenario", "impact", "evidence", "fix")
        finding = {"location": ["位置未確定"], **dict.fromkeys(names, "x")}
        subprocess.run(
            ["/bin/bash", "-c", request["submission"]["finish"]],
            input=json.dumps({"findings": [finding] * count, "unverified": []}),
            check=True,
            capture_output=True,
            encoding="utf-8",
        )

    def check_fix_safety(self):
        targets = json.dumps(["a.py"])
        (self.root / "a.py").write_text("a = 1\n", encoding="utf-8")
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

        given = {
            "target_file": self.write("t.txt", "設計書"),
            "level": "major",
            "scope_file": self.write("s.txt", "ここまで"),
            "focus_file": self.write("f.txt", "権限"),
            "identifiers": "dl-abc123 dl-abc124",
        }
        options = ("--level", "--scope-file", "--focus-file", "--reference-ids")
        first = self.publish("claude", given, ("--target-file", *options))
        request = json.loads(Path(first["request_path"]).read_text(encoding="utf-8"))
        self.assertEqual(request["target"], "設計書")
        self.assertEqual((request["scope"], request["focus"]), ("ここまで", "権限"))
        self.assertEqual(request["reference_ids"], ["dl-abc123", "dl-abc124"])
        # 使い終えた入力は残らない
        self.assertFalse(Path(given["scope_file"]).exists())

        place = {"review_id": first["review_id"], "round_number": "1"}
        for keep in ((), ("--after-approval",)):
            state = self.runner.state("claude")
            state["statuses"] = {session["conversation_id"]: ["busy", "idle"]}
            self.runner.set_state("claude", state)
            self.assertTrue(self.resident("wait", {}, keep)["observed_busy"])

        receive = SHARED + "body_resolve_findings.py"
        self.assertIn("errors", self.call(receive, place, expect=1))
        self.reply(request, 4)
        self.assertTrue(Path(self.call(receive, place)["path"]).is_file())

        place["round_number"] = str(
            self.call(SHARED + "advance_round.py", place)["round_number"]
        )
        handled = {
            **place,
            "fixed_ids": "1",
            "left_ids": "2",
            "rejected_file": self.write("r.json", [{"finding_id": 3, "reason": "r"}]),
            "questions_file": self.write("q.json", [{"finding_id": 4, "reason": "q"}]),
        }
        again = ("--review-id", "--fixed", "--left", "--rejected-file")
        second = self.publish("claude", handled, (*again, "--questions-file"))
        request = json.loads(Path(second["request_path"]).read_text(encoding="utf-8"))
        self.assertEqual(request["previous"]["fixed"], [1])

        self.call(SHARED + "delete_review.py", place)
        self.assertFalse(Path(first["review_dir"]).exists())
        self.assertTrue(self.resident("finish", claude)["stopped"])

    def check_codex(self):
        codex = {"backend": "codex"}
        self.assertEqual(self.resident("ensure", codex)["conversation_id"], "th-1")
        given = {"target_file": self.write("t.txt", "設計書")}
        published = self.publish("codex", given, ("--target-file",))
        place = {"review_id": published["review_id"], "round_number": "1"}
        self.resident("signal", place)
        signal = Path(published["signal_path"]).read_text(encoding="utf-8")
        self.assertEqual(self.runner.calls("codex")[-1][-1], signal)
        result = self.call(SHARED + "body_resolve_findings.py", place)
        self.assertTrue(Path(result["path"]).is_file())
        self.resident("finish", codex)


if __name__ == "__main__":
    unittest.main()
