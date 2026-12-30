"""review 本体（SKILL.md）の契約テスト（DES-084 §7 の契約テスト対象）。

本体の定義に書かれた script の呼び方が、実際の引数と一致することを確かめる。定義の呼び方を
一時ディレクトリで実際に実行する。Claude Code の実 Agent 起動は unittest の検証対象にしない。

文面だけを見る検査（吟味の指示・Agent の起動・終端の経路）は `lint/provisional/lint_review_skill.py` にある。

置き場: `plugins/forge/skills/review/` のテストは `tests/forge/review/` に置く規約（テストディレクトリ名は
スキルディレクトリ名と一致させる）に従う。reviewer.md / evaluator.md の契約テスト（`tests/forge/agent-review/`）は
Agent の定義を対象にしており、本テストは review スキルの定義を対象にする。
"""

import json
import re
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests import REPO_ROOT
from tests.forge.helpers import write_severity_catalog

PLUGIN_ROOT = REPO_ROOT / "plugins" / "forge"
SKILL_PATH = PLUGIN_ROOT / "skills" / "review" / "SKILL.md"
SCRIPT_DIR = PLUGIN_ROOT / "scripts" / "review"

SKILL_DIR_SCRIPT_DIR = PLUGIN_ROOT / "skills" / "review" / "scripts"

# 本体が本書の仕組みで呼ぶ script（`${CLAUDE_PLUGIN_ROOT}` 起点のもの）
EXPECTED_PLUGIN_ROOT_SCRIPTS = {"resolve_review_backend"}

# 単位の編成から終端までを担う script（`${CLAUDE_SKILL_DIR}` 起点のもの）。本体が呼ぶ順に並べる
UNIT_SCRIPTS_IN_ORDER = (
    "begin_units",
    "add_unit",
    "publish_units",
    "resolve_units",
    "advance_units",
    "delete_units",
)


def _between(text, start, end=None):
    """``start`` を含む行から、``end`` を含む行の手前までを返す。"""
    begin = text.index(start)
    if end is None:
        return text[begin:]
    return text[begin : text.index(end, begin)]


class ReviewSkillContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = SKILL_PATH.read_text(encoding="utf-8")
        cls.step7 = _between(cls.text, "### Step 7: ", "### Step 7.5:")

    # --- script の呼び方 ---

    def _documented_commands(self, prefix='python3 "${CLAUDE_PLUGIN_ROOT}/'):
        """``prefix`` で始まる ``python3`` の呼び方を、script 名 → 1 行 の対応で返す。

        同じ script を複数の箇所で呼ぶときは、同じ呼び方でなければならない。
        """
        commands = {}
        lines = self.text.splitlines()
        i = 0
        while i < len(lines):
            line = lines[i].strip()
            if line.startswith(prefix):
                joined = line
                while joined.endswith("\\"):
                    i += 1
                    joined = joined[:-1].rstrip() + " " + lines[i].strip()
                name = re.search(r"/([A-Za-z0-9_]+)\.py\"", joined).group(1)
                if name in commands:
                    self.assertEqual(
                        commands[name], joined, f"{name} の呼び方が複数ある"
                    )
                commands[name] = joined
            i += 1
        return commands

    def _unit_commands(self):
        return self._documented_commands('python3 "${CLAUDE_SKILL_DIR}/scripts/')

    def _materialize(self, line, project_root, extra, keep=()):
        """呼び方を実行できる argv にする。``keep`` に挙げた任意の引数だけを残し、他は取り除く。"""
        line = re.sub(r"\[--backend <name>\]\s*", "", line)

        def optional(match):
            return match.group(0)[1:-1] if match.group(1) in keep else ""

        line = re.sub(r"\[(--[a-z-]+)[^\]]*\]", optional, line)
        line = line.replace("${CLAUDE_PLUGIN_ROOT}", str(PLUGIN_ROOT))
        line = line.replace(
            "${CLAUDE_SKILL_DIR}", str(PLUGIN_ROOT / "skills" / "review")
        )
        line = line.replace("${CLAUDE_PROJECT_DIR}", str(project_root))
        for placeholder, value in extra.items():
            line = line.replace(placeholder, value)
        argv = shlex.split(line)
        self.assertEqual(argv[0], "python3")
        return [sys.executable, *argv[1:]]

    def test_documented_plugin_root_scripts_are_exactly_the_expected_ones(self):
        self.assertEqual(set(self._documented_commands()), EXPECTED_PLUGIN_ROOT_SCRIPTS)

    def test_documented_unit_scripts_include_all_of_the_unit_scripts_in_order(self):
        """単位の編成から終端までの script を、すべて、この順で初めて挙げている。"""
        commands = self._unit_commands()
        self.assertTrue(set(UNIT_SCRIPTS_IN_ORDER) <= set(commands))
        # 削除は止まる経路（検索の失敗・網羅漏れ）でも呼ばれるため、最後の呼び出しの位置で見る
        positions = [
            self.text.index(f"/scripts/{name}.py")
            for name in UNIT_SCRIPTS_IN_ORDER[:-1]
        ]
        positions.append(self.text.rindex(f"/scripts/{UNIT_SCRIPTS_IN_ORDER[-1]}.py"))
        self.assertEqual(positions, sorted(positions))

    def test_documented_script_calls_match_the_actual_arguments(self):
        """定義に書かれた呼び方を実際に実行して、引数が実際の script と一致することを確かめる。"""
        commands = {**self._documented_commands(), **self._unit_commands()}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            target = root / "a.md"
            target.write_text("# a\n", encoding="utf-8")
            reference = root / "rule.md"
            reference.write_text("# rule\n\n## 節\n\n本文\n", encoding="utf-8")
            located = root / "located.json"
            located.write_text(
                json.dumps(
                    {
                        "items": [
                            {
                                "dlid": "dl-sec001",
                                "status": "resolved",
                                "kind": "section",
                                "located": True,
                                "path": "rule.md",
                                "start_line": 3,
                                "end_line": 5,
                            }
                        ],
                        "all_located": True,
                        "problems": [],
                    }
                ),
                encoding="utf-8",
            )
            focus = root / "focus.txt"
            focus.write_text("重点観点\n複数行\n", encoding="utf-8")
            scope = root / "scope.txt"
            scope.write_text("到達目標\n", encoding="utf-8")
            extra = {
                "{持ち分の絶対パス…}": str(target),
                "{located_file}": str(located),
                "{参照の DLID…}": "dl-sec001",
                "<diff|branch|files|dirs>": "files",
                "a,b,...": "a.md",
                "{focus_file}": str(focus),
                "{scope_file}": str(scope),
            }

            def run(name, extra_values=None, keep=(), expect=0):
                argv = self._materialize(
                    commands[name], root, {**extra, **(extra_values or {})}, keep
                )
                completed = subprocess.run(argv, capture_output=True, text=True)
                self.assertEqual(
                    completed.returncode,
                    expect,
                    f"{name}: {completed.stdout}{completed.stderr}",
                )
                return json.loads(completed.stdout)

            backend = run("resolve_review_backend")
            self.assertEqual(backend["status"], "success")
            self.assertEqual(set(backend["retains_context"]), set(backend["order"]))

            roster_id = run("begin_units")["roster_id"]
            ids = {"{roster_id}": roster_id}
            measured = run(
                "measure_files",
                keep=("--project-root", "--reference-ids"),
            )
            self.assertEqual(measured["reference_ids"], ["dl-sec001"])
            self.assertEqual(measured["references_chars"], len("## 節\n\n本文\n"))
            self.assertNotIn("references", measured)
            self.assertEqual(
                run("add_unit", ids, keep=("--reference-ids",)),
                {"unit_index": 1},
            )
            published = run(
                "publish_units",
                ids,
                keep=("--files", "--focus-file", "--scope-file"),
            )
            self.assertEqual(published["round_number"], 1)
            self.assertEqual([u["unit_index"] for u in published["units"]], [1])
            review_id = published["units"][0]["review_id"]
            # 受け渡しファイルは、公開に成功したときに publish_units が削除する
            self.assertFalse(focus.exists())
            self.assertFalse(scope.exists())

            round_ids = {**ids, "{round_number}": "1"}
            # 所見・評価が正常に書き終えられていない間は、読み出しが失敗して errors を返す
            self.assertIn("errors", run("resolve_units", round_ids, expect=1))

            def call(script, *args, stdin=""):
                completed = subprocess.run(
                    [
                        sys.executable,
                        str(SCRIPT_DIR / script),
                        str(root),
                        review_id,
                        "1",
                        *args,
                    ],
                    input=stdin,
                    capture_output=True,
                    text=True,
                    check=True,
                )
                return json.loads(completed.stdout)

            call(
                "reviewer_finish.py",
                stdin=json.dumps([{"location": [f"{target}:1"], "body": "所見\n"}]),
            )
            call(
                "evaluator_add_evaluation.py",
                "--disposition",
                "valid",
                "--severity",
                "major",
                "--basis",
                write_severity_catalog(root),
                "--findings",
                "1",
                "--confidence",
                "confirmed",
                "--fix-confident",
                "true",
                stdin="根拠\n",
            )
            call("evaluator_finish.py")

            resolved = run("resolve_units", round_ids)
            self.assertEqual(resolved["actionable_total"], 1)
            unit = resolved["units"][0]
            self.assertEqual(unit["review_id"], review_id)
            self.assertTrue(Path(unit["findings"]).is_file())
            self.assertTrue(Path(unit["evaluations"]).is_file())
            self.assertEqual(run("advance_units", round_ids), {"round_number": 2})
            self.assertTrue(
                (root / ".temp" / "forge" / "review" / review_id / "2").is_dir()
            )
            self.assertEqual(run("delete_units", ids), {})
            self.assertFalse((root / ".temp" / "forge" / "review" / review_id).exists())
            self.assertFalse((root / ".temp" / "forge" / "review" / roster_id).exists())

    def test_unit_scripts_document_every_option_they_have(self):
        """呼び方が挙げる ``--xxx`` が各 script の実際の引数に存在し、逆も欠けていない。"""
        commands = self._unit_commands()
        for name in UNIT_SCRIPTS_IN_ORDER:
            helps = subprocess.run(
                [sys.executable, str(SKILL_DIR_SCRIPT_DIR / f"{name}.py"), "--help"],
                capture_output=True,
                text=True,
                check=True,
            ).stdout
            actual = set(re.findall(r"--[a-z][a-z-]*", helps)) - {"--help"}
            documented = set(re.findall(r"--[a-z][a-z-]*", commands[name]))
            self.assertEqual(documented, actual, name)

    def test_split_by_location_call_matches_the_actual_arguments(self):
        """位置の振り分けは script に任せ、所見の結果のパスを渡す（JSON を引数へ埋め込まない）。"""
        step7 = self.step7
        match = re.search(
            r'(?m)^\s*(python3 "\$\{CLAUDE_SKILL_DIR\}/scripts/split_by_location\.py" .*)$',
            step7,
        )
        self.assertIsNotNone(match, "split_by_location.py の呼び方が Step 7 に無い")
        self.assertNotIn("--findings-json", self.text)
        with tempfile.TemporaryDirectory() as tmp:
            findings = Path(tmp) / "review_result.json"
            findings.write_text(
                json.dumps(
                    {
                        "findings": [
                            {"finding_id": 1, "location": ["/abs/a.md:1"], "body": "x"},
                            {"finding_id": 2, "location": ["位置未確定"], "body": "y"},
                        ],
                        "exit": "0",
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            line = (
                match.group(1)
                .replace("${CLAUDE_SKILL_DIR}", str(PLUGIN_ROOT / "skills" / "review"))
                .replace("{findings_path}", str(findings))
            )
            argv = shlex.split(line)
            completed = subprocess.run(
                [sys.executable, *argv[1:]], capture_output=True, text=True
            )
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        payload = json.loads(completed.stdout)
        self.assertEqual([f["finding_id"] for f in payload["located"]], [1])
        self.assertEqual([f["finding_id"] for f in payload["unlocated"]], [2])


if __name__ == "__main__":
    unittest.main()
