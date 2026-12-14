#!/usr/bin/env python3
"""collect_required_reading.py（必読収集の土台 RD-01）の契約テスト。"""

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


from tests import REPO_ROOT

SCRIPT = (
    REPO_ROOT
    / "plugins"
    / "forge"
    / "skills"
    / "start-implement"
    / "scripts"
    / "collect_required_reading.py"
)

_SPEC = importlib.util.spec_from_file_location("collect_required_reading", SCRIPT)
collect_module = importlib.util.module_from_spec(_SPEC)
sys.modules["collect_required_reading"] = collect_module
_SPEC.loader.exec_module(collect_module)

DOC_STRUCTURE = """\
rules:
  root_dirs:
    - docs/rules/
  doc_types_map:
    docs/rules/: rule
  patterns:
    target_glob: "**/*.md"
    exclude: []

specs:
  root_dirs:
    - "docs/specs/**/design/"
    - "docs/specs/**/requirements/"
  doc_types_map:
    "docs/specs/**/design/": design
    "docs/specs/**/requirements/": requirement
  patterns:
    target_glob: "**/*.md"
    exclude: []
"""

DES_DOC = "docs/specs/f/design/DES-001_x_detail.md"
REQ_DOC = "docs/specs/f/requirements/REQ-001_x_detail.md"
#: 同じ feature の基本の文書
DES_BASIC = "docs/specs/f/design/DES-002_basic.md"
REQ_BASIC = "docs/specs/f/requirements/REQ-002_basic.md"


def _task(
    task_id="TASK-001",
    design_section_ids=("dl-des001",),
    required_documents=(),
    required_files=(),
):
    return {
        "task_id": task_id,
        "title": task_id,
        "priority": 50,
        "status": "pending",
        "design_section_ids": list(design_section_ids),
        "depends_on": [],
        "group_id": None,
        "build_check": "per_task",
        "description": ["x"],
        "acceptance_criteria": None,
        "required_documents": list(required_documents),
        "required_files": list(required_files),
    }


def _item(dlid, path, start=1, end=1, kind="section", heading=None):
    return {
        "dlid": dlid,
        "status": "resolved",
        "kind": kind,
        "path": path,
        "heading": heading if kind == "section" else None,
        "located": True,
        "start_line": start,
        "end_line": end,
        "recorded_paths": [],
    }


def _unresolved_item(dlid, status="no_record"):
    return {
        "dlid": dlid,
        "status": status,
        "kind": None,
        "path": None,
        "heading": None,
        "located": False,
        "start_line": None,
        "end_line": None,
        "recorded_paths": [],
    }


def _doc(spec_type, body):
    front = f"---\nspec_type: {spec_type}\n---\n" if spec_type else ""
    return front + body


#: feature の設計書（詳細。spec_type を持たない）。節 A（2〜7 行目）は要件の節 dl-req003 を直書きし、
#: 要件の節（dl-req001）と ADR（dl-adr001）をリンクで参照する。節 B は別の要件（dl-req002）を参照する
DES_TEXT = _doc(
    None,
    """# 設計
## 節 A dl-des001
[REQ-001 §1][dl-req001] と [ADR][adr] に従い、dl-req003 を実現する。
```
[コードの中][dl-req009]
```
## 節 B dl-des002
[REQ-001 §2][dl-req002]

[dl-req001]: ../requirements/REQ-001_x_detail.md#a "0123abcd dl-req001"
[dl-req002]: ../requirements/REQ-001_x_detail.md#b "0123abcd dl-req002"
[dl-req009]: ../requirements/REQ-001_x_detail.md#z "0123abcd dl-req009"
[adr]: ../adr/ADR-001.md "0123abcd dl-adr001"
""",
)
DES_A = (2, 7)  # 節 A の行の範囲（1 始まり、終端を含む）


class _ProjectCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        (self.root / ".doc_structure.yaml").write_text(DOC_STRUCTURE, encoding="utf-8")

    def write(self, rel, text="x\n"):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return rel

    def write_specs(self, requirement_type=None):
        """feature の設計書・要件定義書と、同じ feature の基本の文書を置く。"""
        self.write(DES_DOC, DES_TEXT)
        self.write(DES_BASIC, _doc("design_basic", "# 基本設計\n"))
        self.write(
            REQ_DOC,
            _doc(
                requirement_type,
                "# 要件\n## a dl-req001\n## b dl-req002\n## c dl-req003\n",
            ),
        )
        self.write(REQ_BASIC, _doc("requirement_basic", "# 基本要件\n"))

    def collect(self, task, items=None):
        resolved = None if items is None else {item["dlid"]: item for item in items}
        return collect_module.collect_required_reading(
            {"tasks": [task]}, task["task_id"], str(self.root), resolved
        )

    def all_items(self):
        return [
            _item("dl-des001", DES_DOC, *DES_A, heading="節 A dl-des001"),
            _item("dl-req003", REQ_DOC, 4, 4, heading="c dl-req003"),
            _item("dl-req001", REQ_DOC, 2, 2, heading="a dl-req001"),
            _item("dl-adr001", "docs/specs/f/adr/ADR-001.md", kind="document"),
        ]


class FirstPassTest(_ProjectCase):
    def test_returns_design_sections_and_documents_to_resolve(self):
        a = self.write("src/a.py")
        result, errors = self.collect(
            _task(required_documents=["DLID-glossary"], required_files=[a])
        )
        self.assertEqual(errors, [])
        self.assertEqual(result["ids_to_resolve"], ["dl-des001", "DLID-glossary"])
        self.assertEqual(result["paths"], [a])
        self.assertEqual(result["problems"], [])


class SecondPassTest(_ProjectCase):
    def test_returns_linked_identifiers_of_the_design_section(self):
        """節の中の直書きとリンクだけを返す。コードブロックの中・他の節のリンクは返さない。"""
        self.write_specs()
        result, errors = self.collect(
            _task(), [_item("dl-des001", DES_DOC, *DES_A, heading="節 A dl-des001")]
        )
        self.assertEqual(errors, [])
        self.assertEqual(
            result["ids_to_resolve"], ["dl-req003", "dl-req001", "dl-adr001"]
        )
        self.assertEqual(result["paths"], [DES_DOC])
        self.assertEqual(
            result["design_sections"],
            [
                {
                    "id": "dl-des001",
                    "path": DES_DOC,
                    "heading": "節 A dl-des001",
                    "start_line": 2,
                    "end_line": 7,
                }
            ],
        )

    def test_required_document_must_be_a_document(self):
        self.write_specs()
        result, _ = self.collect(
            _task(required_documents=["dl-req001"]),
            self.all_items(),
        )
        self.assertTrue(any("文書ではなく節" in p for p in result["problems"]))

    def test_design_section_must_be_a_section_of_a_design_document(self):
        self.write_specs()
        for item, expected in (
            (_item("dl-des001", DES_DOC, kind="document"), "節ではなく文書"),
            (
                _item("dl-des001", REQ_DOC, 2, 2, heading="a"),
                "設計書の節ではありません",
            ),
        ):
            with self.subTest(expected=expected):
                result, _ = self.collect(_task(), [item])
                self.assertTrue(any(expected in p for p in result["problems"]), result)

    def test_unresolved_design_section_is_reported(self):
        """削除された文書を指す識別子は、タスクの前に止めるため問題に載る。"""
        result, errors = self.collect(_task(), [_unresolved_item("dl-des001")])
        self.assertEqual(errors, [])
        self.assertEqual(result["ids_to_resolve"], [])
        self.assertTrue(
            any("dl-des001" in p and "no_record" in p for p in result["problems"])
        )


class ThirdPassTest(_ProjectCase):
    def test_adds_requirement_sections_and_basic_documents(self):
        self.write_specs()
        glossary = self.write("docs/specs/f/glossary/g.md")
        items = self.all_items() + [_item("DLID-glossary", glossary, kind="document")]
        result, errors = self.collect(
            _task(required_documents=["DLID-glossary"]), items
        )
        self.assertEqual(errors, [])
        self.assertEqual(result["ids_to_resolve"], [])
        self.assertEqual(result["problems"], [])
        # ADR は要件定義書ではないので加えない
        self.assertEqual(
            result["paths"], [glossary, DES_DOC, REQ_DOC, DES_BASIC, REQ_BASIC]
        )
        # 直書きした要件の節も、リンクした要件の節も載る
        self.assertEqual(
            [(s["id"], s["path"]) for s in result["requirement_sections"]],
            [("dl-req003", REQ_DOC), ("dl-req001", REQ_DOC)],
        )
        self.assertNotIn("unclassified_documents", result)

    def test_feature_without_basic_documents_is_not_a_problem(self):
        self.write_specs()
        (self.root / DES_BASIC).unlink()
        (self.root / REQ_BASIC).unlink()
        result, _ = self.collect(_task(), self.all_items())
        self.assertEqual(result["problems"], [])
        self.assertEqual(result["paths"], [DES_DOC, REQ_DOC])

    def test_basic_documents_of_other_features_are_not_paired(self):
        # feature の外の基本の文書は、計画書の required_documents が指す
        self.write_specs()
        other = self.write(
            "docs/specs/g/design/DES-009_other.md", _doc("design_basic", "# x\n")
        )
        result, _ = self.collect(_task(), self.all_items())
        self.assertNotIn(other, result["paths"])
        self.assertEqual(result["problems"], [])

    def test_spec_type_of_the_other_kind_is_reported(self):
        self.write_specs(requirement_type="design_detail")
        result, _ = self.collect(_task(), self.all_items())
        self.assertTrue(
            any("requirement の文書の値ではありません" in p for p in result["problems"])
        )

    def test_unresolved_link_target_is_reported(self):
        self.write_specs()
        items = self.all_items()
        items[2] = _unresolved_item("dl-req001", "not_at_recorded_path")
        result, _ = self.collect(_task(), items)
        self.assertTrue(any("dl-req001" in p for p in result["problems"]))

    def test_missing_paths_are_listed(self):
        self.write_specs()
        result, _ = self.collect(
            _task(required_files=["src/none.py"]), self.all_items()
        )
        self.assertEqual(result["missing_paths"], ["src/none.py"])
        self.assertTrue(any("実在しない" in p for p in result["problems"]))


class TaskErrorsTest(_ProjectCase):
    def test_unknown_task_id_is_error(self):
        result, errors = collect_module.collect_required_reading(
            {"tasks": [_task("TASK-001")]}, "TASK-999", str(self.root)
        )
        self.assertIsNone(result)
        self.assertTrue(errors)

    def test_old_format_task_is_error(self):
        task = _task()
        del task["required_files"]
        task["required_reading"] = []
        result, errors = self.collect(task)
        self.assertIsNone(result)
        self.assertTrue(any("required_reading" in e for e in errors), errors)

    def test_missing_doc_structure_is_error(self):
        (self.root / ".doc_structure.yaml").unlink()
        result, errors = self.collect(_task())
        self.assertIsNone(result)
        self.assertTrue(errors)


class CollectCliTest(_ProjectCase):
    def run_cli(self, plan, task_id, resolved_files=()):
        plan_path = self.root / "plan.json"
        plan_path.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
        argv = [
            sys.executable,
            str(SCRIPT),
            "--plan-path",
            str(plan_path),
            "--task-id",
            task_id,
            "--project-root",
            str(self.root),
        ]
        for resolved_file in resolved_files:
            argv += ["--resolved-file", str(resolved_file)]
        return subprocess.run(argv, capture_output=True, text=True)

    def write_resolved(self, name, items):
        path = self.root / ".temp" / "forge" / "resolve-db-ids" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps({"items": items, "problems": []}, ensure_ascii=False),
            encoding="utf-8",
        )
        return path

    def test_three_passes_and_files_deleted_only_at_the_end(self):
        self.write_specs()
        plan = {"tasks": [_task()]}
        out = json.loads(self.run_cli(plan, "TASK-001").stdout)
        self.assertEqual(out["ids_to_resolve"], ["dl-des001"])

        first = self.write_resolved("located-1.json", self.all_items()[:1])
        proc = self.run_cli(plan, "TASK-001", [first])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(
            json.loads(proc.stdout)["ids_to_resolve"],
            ["dl-req003", "dl-req001", "dl-adr001"],
        )
        self.assertTrue(first.exists())

        second = self.write_resolved("located-2.json", self.all_items()[1:])
        proc = self.run_cli(plan, "TASK-001", [first, second])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = json.loads(proc.stdout)
        self.assertEqual(out["ids_to_resolve"], [])
        self.assertEqual(out["problems"], [])
        self.assertEqual(out["paths"], [DES_DOC, REQ_DOC, DES_BASIC, REQ_BASIC])
        self.assertFalse(first.exists())
        self.assertFalse(second.exists())

    def test_unreadable_resolved_file_exit_1(self):
        proc = self.run_cli(
            {"tasks": [_task()]}, "TASK-001", [self.root / "absent.json"]
        )
        self.assertEqual(proc.returncode, 1)
        self.assertTrue(json.loads(proc.stdout)["errors"])

    def test_malformed_resolved_file_exit_1_and_is_kept(self):
        path = self.root / "resolved.json"
        path.write_text('{"results": []}', encoding="utf-8")
        proc = self.run_cli({"tasks": [_task()]}, "TASK-001", [path])
        self.assertEqual(proc.returncode, 1)
        self.assertIn("items", json.loads(proc.stdout)["errors"][0])
        self.assertTrue(path.exists())

    def test_error_exit_1_with_errors_array(self):
        proc = self.run_cli({"tasks": [_task()]}, "TASK-999")
        self.assertEqual(proc.returncode, 1)
        out = json.loads(proc.stdout)
        self.assertEqual(out["status"], "error")
        self.assertTrue(out["errors"])

    def test_unreadable_plan_exit_1(self):
        proc = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--plan-path",
                str(self.root / "absent.json"),
                "--task-id",
                "TASK-001",
                "--project-root",
                str(self.root),
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 1)
        self.assertTrue(json.loads(proc.stdout)["errors"])

    def test_missing_argument_exit_2(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT)], capture_output=True, text=True
        )
        self.assertEqual(proc.returncode, 2)


if __name__ == "__main__":
    unittest.main()
