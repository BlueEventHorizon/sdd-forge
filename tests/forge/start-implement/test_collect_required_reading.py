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

REQ_DOC = "docs/specs/f/requirements/REQ-001_x.md"


def _task(task_id="TASK-001", design_id=None, required_reading=None):
    return {
        "task_id": task_id,
        "title": task_id,
        "priority": 50,
        "status": "pending",
        "design_id": design_id,
        "depends_on": [],
        "group_id": None,
        "build_check": "per_task",
        "description": ["x"],
        "acceptance_criteria": None,
        "required_reading": required_reading if required_reading is not None else [],
    }


def _trace(design_id, requirement_ids):
    return {
        "design_id": design_id,
        "title": design_id,
        "requirement_ids": requirement_ids,
        "task_ids": ["TASK-001"],
    }


def _req(requirement_id, label):
    return {
        "requirement_id": requirement_id,
        "label": label,
        "title": "x",
        "design_id": "DES-001",
        "status": "pending",
    }


def _section_item(dlid, start, end, path=REQ_DOC, heading=None):
    return {
        "dlid": dlid,
        "status": "resolved",
        "kind": "section",
        "path": path,
        "heading": heading or f"FNC: x {dlid}",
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

    def collect(self, task, design_traceability=None, requirements=None, items=None):
        plan = {"tasks": [task]}
        if design_traceability is not None:
            plan["design_traceability"] = design_traceability
        if requirements is not None:
            plan["requirements_traceability"] = requirements
        resolved = None if items is None else {item["dlid"]: item for item in items}
        return collect_module.collect_required_reading(
            plan, task["task_id"], str(self.root), resolved
        )


class CollectFunctionTest(_ProjectCase):
    def test_required_reading_is_added_as_is(self):
        a = self.write("docs/rules/a.md")
        b = self.write("src/b.py")
        result, errors = self.collect(_task(required_reading=[a, b]))
        self.assertEqual(errors, [])
        self.assertEqual(result["paths"], [a, b])
        self.assertEqual(result["missing_paths"], [])
        self.assertEqual(result["problems"], [])

    def test_null_design_id_does_not_add_design_doc(self):
        a = self.write("docs/rules/a.md")
        self.write("docs/specs/f/design/DES-001_x.md")
        result, errors = self.collect(_task(design_id=None, required_reading=[a]))
        self.assertEqual(errors, [])
        self.assertEqual(result["paths"], [a])
        self.assertEqual(result["design_lookup"]["status"], "not_applicable")

    def test_design_doc_is_added_when_design_id_given(self):
        a = self.write("docs/rules/a.md")
        design = self.write("docs/specs/f/design/DES-001_x.md")
        result, errors = self.collect(_task(design_id="DES-001", required_reading=[a]))
        self.assertEqual(errors, [])
        self.assertEqual(result["paths"], [a, design])
        self.assertEqual(result["design_lookup"]["status"], "found")
        self.assertEqual(result["problems"], [])

    def test_duplicates_are_removed(self):
        a = self.write("docs/rules/a.md")
        design = self.write("docs/specs/f/design/DES-001_x.md")
        result, errors = self.collect(
            _task(design_id="DES-001", required_reading=[a, design, a])
        )
        self.assertEqual(errors, [])
        self.assertEqual(result["paths"], [a, design])

    def test_design_doc_not_found_is_reported(self):
        a = self.write("docs/rules/a.md")
        result, errors = self.collect(_task(design_id="DES-009", required_reading=[a]))
        self.assertEqual(errors, [])
        self.assertEqual(result["paths"], [a])
        self.assertEqual(result["design_lookup"]["status"], "not_found")
        self.assertEqual(len(result["problems"]), 1)
        self.assertIn("DES-009", result["problems"][0])

    def test_multiple_design_docs_are_reported(self):
        first = self.write("docs/specs/f/design/DES-002_a.md")
        second = self.write("docs/specs/g/design/DES-002_b.md")
        result, errors = self.collect(_task(design_id="DES-002"))
        self.assertEqual(errors, [])
        self.assertEqual(result["paths"], [])
        self.assertEqual(result["design_lookup"]["status"], "ambiguous")
        self.assertEqual(
            sorted(result["design_lookup"]["matches"]), sorted([first, second])
        )
        self.assertIn("複数", result["problems"][0])

    def test_design_named_with_hyphen_after_id_is_found(self):
        """ID の後ろが `_` でない命名（`DES-008-content-rules.md`）でも見つかる"""
        design = self.write("docs/specs/design/DES-008-content-rules.md")
        result, errors = self.collect(_task(design_id="DES-008"))
        self.assertEqual(errors, [])
        self.assertEqual(result["paths"], [design])
        self.assertEqual(result["design_lookup"]["status"], "found")

    def test_a_longer_design_id_is_not_adopted_in_place_of_a_missing_id(self):
        """DES-1 が無く DES-10 だけがあるとき、別 ID の文書で補わず、見つからないと報告する"""
        self.write("docs/specs/design/DES-10_other.md")
        result, errors = self.collect(_task(design_id="DES-1"))
        self.assertEqual(errors, [])
        self.assertEqual(result["paths"], [])
        self.assertEqual(result["design_lookup"]["status"], "not_found")

    def test_first_pass_returns_requirement_ids_to_resolve(self):
        """1 回目（解決結果なし）は、要件の文書を探さず、解決すべき識別子だけを返す"""
        design = self.write("docs/specs/f/design/DES-001_x.md")
        self.write(REQ_DOC)
        result, errors = self.collect(
            _task(design_id="DES-001"),
            design_traceability=[_trace("DES-001", ["dl-aaa111", "dl-bbb222"])],
        )
        self.assertEqual(errors, [])
        self.assertEqual(result["paths"], [design])
        self.assertEqual(result["requirement_ids"], ["dl-aaa111", "dl-bbb222"])
        self.assertEqual(
            result["unresolved_requirement_ids"], ["dl-aaa111", "dl-bbb222"]
        )
        self.assertEqual(result["requirement_sections"], [])
        self.assertEqual(result["problems"], [])

    def test_second_pass_adds_requirement_doc_and_sections(self):
        a = self.write("docs/rules/a.md")
        design = self.write("docs/specs/f/design/DES-001_x.md")
        req = self.write(REQ_DOC)
        result, errors = self.collect(
            _task(design_id="DES-001", required_reading=[a]),
            design_traceability=[_trace("DES-001", ["dl-aaa111", "dl-bbb222"])],
            requirements=[
                _req("dl-aaa111", "REQ-001 FNC-001"),
                _req("dl-bbb222", "REQ-001 FNC-002"),
            ],
            items=[
                _section_item("dl-bbb222", 20, 30),
                _section_item("dl-aaa111", 5, 19),
            ],
        )
        self.assertEqual(errors, [])
        # 同じ要件定義書は 1 回だけ加える
        self.assertEqual(result["paths"], [a, design, req])
        self.assertEqual(result["unresolved_requirement_ids"], [])
        self.assertEqual(result["problems"], [])
        sections = result["requirement_sections"]
        # 計画書の順
        self.assertEqual(
            [
                (s["requirement_id"], s["label"], s["start_line"], s["end_line"])
                for s in sections
            ],
            [
                ("dl-aaa111", "REQ-001 FNC-001", 5, 19),
                ("dl-bbb222", "REQ-001 FNC-002", 20, 30),
            ],
        )
        self.assertEqual(sections[0]["path"], req)
        self.assertEqual(sections[0]["kind"], "section")

    def test_document_requirement_has_no_heading(self):
        design = self.write("docs/specs/f/design/DES-001_x.md")
        req = self.write(REQ_DOC)
        item = {
            "dlid": "dl-doc001",
            "status": "resolved",
            "kind": "document",
            "path": req,
            "heading": None,
            "located": True,
            "start_line": 1,
            "end_line": 40,
            "recorded_paths": [],
        }
        result, errors = self.collect(
            _task(design_id="DES-001"),
            design_traceability=[_trace("DES-001", ["dl-doc001"])],
            requirements=[_req("dl-doc001", "REQ-001")],
            items=[item],
        )
        self.assertEqual(errors, [])
        self.assertEqual(result["paths"], [design, req])
        self.assertEqual(result["requirement_sections"][0]["kind"], "document")
        self.assertIsNone(result["requirement_sections"][0]["heading"])

    def test_requirement_missing_from_resolved_result_is_reported(self):
        self.write("docs/specs/f/design/DES-001_x.md")
        self.write(REQ_DOC)
        result, errors = self.collect(
            _task(design_id="DES-001"),
            design_traceability=[_trace("DES-001", ["dl-aaa111", "dl-bbb222"])],
            items=[_section_item("dl-aaa111", 5, 19)],
        )
        self.assertEqual(errors, [])
        self.assertEqual(result["unresolved_requirement_ids"], ["dl-bbb222"])
        self.assertEqual(len(result["problems"]), 1)
        self.assertIn("dl-bbb222", result["problems"][0])

    def test_unresolved_requirement_is_reported_with_label(self):
        design = self.write("docs/specs/f/design/DES-001_x.md")
        result, errors = self.collect(
            _task(design_id="DES-001"),
            design_traceability=[_trace("DES-001", ["dl-aaa111"])],
            requirements=[_req("dl-aaa111", "REQ-001 FNC-001")],
            items=[_unresolved_item("dl-aaa111", "not_at_recorded_path")],
        )
        self.assertEqual(errors, [])
        self.assertEqual(result["paths"], [design])
        self.assertEqual(result["requirement_sections"], [])
        self.assertEqual(len(result["problems"]), 1)
        self.assertIn("REQ-001 FNC-001（dl-aaa111）", result["problems"][0])
        self.assertIn("not_at_recorded_path", result["problems"][0])

    def test_unlocated_requirement_is_reported(self):
        self.write("docs/specs/f/design/DES-001_x.md")
        self.write(REQ_DOC)
        item = _section_item("dl-aaa111", None, None)
        item["located"] = False
        result, errors = self.collect(
            _task(design_id="DES-001"),
            design_traceability=[_trace("DES-001", ["dl-aaa111"])],
            items=[item],
        )
        self.assertEqual(errors, [])
        self.assertEqual(result["requirement_sections"], [])
        self.assertIn("確かめられません", result["problems"][0])

    def test_only_the_requirements_of_this_design_are_used(self):
        design = self.write("docs/specs/f/design/DES-001_x.md")
        req = self.write(REQ_DOC)
        result, errors = self.collect(
            _task(design_id="DES-001"),
            design_traceability=[
                _trace("DES-001", ["dl-aaa111"]),
                _trace("DES-002", ["dl-bbb222"]),
            ],
            items=[_section_item("dl-aaa111", 5, 19)],
        )
        self.assertEqual(errors, [])
        self.assertEqual(result["requirement_ids"], ["dl-aaa111"])
        self.assertEqual(result["paths"], [design, req])
        self.assertEqual(result["problems"], [])

    def test_requirement_doc_already_in_required_reading_is_not_duplicated(self):
        design = self.write("docs/specs/f/design/DES-001_x.md")
        req = self.write(REQ_DOC)
        result, errors = self.collect(
            _task(design_id="DES-001", required_reading=[req]),
            design_traceability=[_trace("DES-001", ["dl-aaa111"])],
            items=[_section_item("dl-aaa111", 5, 19)],
        )
        self.assertEqual(errors, [])
        self.assertEqual(result["paths"], [req, design])

    def test_design_without_trace_entry_has_no_requirements(self):
        design = self.write("docs/specs/f/design/DES-001_x.md")
        result, errors = self.collect(
            _task(design_id="DES-001"),
            design_traceability=[_trace("DES-002", ["dl-aaa111"])],
        )
        self.assertEqual(errors, [])
        self.assertEqual(result["paths"], [design])
        self.assertEqual(result["requirement_ids"], [])

    def test_null_design_id_has_no_requirements(self):
        result, errors = self.collect(
            _task(design_id=None),
            design_traceability=[_trace("DES-001", ["dl-aaa111"])],
        )
        self.assertEqual(errors, [])
        self.assertEqual(result["paths"], [])
        self.assertEqual(result["requirement_ids"], [])

    def test_missing_paths_are_listed(self):
        a = self.write("docs/rules/a.md")
        result, errors = self.collect(
            _task(required_reading=[a, "docs/rules/none.md", "src/none.py"])
        )
        self.assertEqual(errors, [])
        self.assertEqual(result["missing_paths"], ["docs/rules/none.md", "src/none.py"])
        self.assertEqual(len(result["problems"]), 1)

    def test_unknown_task_id_is_error(self):
        result, errors = collect_module.collect_required_reading(
            {"tasks": [_task("TASK-001")]}, "TASK-999", str(self.root)
        )
        self.assertIsNone(result)
        self.assertTrue(errors)

    def test_malformed_required_reading_is_error(self):
        task = _task()
        task["required_reading"] = "docs/a.md"
        result, errors = self.collect(task)
        self.assertIsNone(result)
        self.assertTrue(errors)

    def test_missing_doc_structure_is_error_when_design_id_given(self):
        (self.root / ".doc_structure.yaml").unlink()
        result, errors = self.collect(_task(design_id="DES-001"))
        self.assertIsNone(result)
        self.assertTrue(errors)

    def test_missing_doc_structure_is_ok_when_design_id_null(self):
        (self.root / ".doc_structure.yaml").unlink()
        a = self.write("docs/rules/a.md")
        result, errors = self.collect(_task(required_reading=[a]))
        self.assertEqual(errors, [])
        self.assertEqual(result["paths"], [a])


class CollectCliTest(_ProjectCase):
    def run_cli(self, plan, task_id, resolved_file=None):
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
        if resolved_file is not None:
            argv += ["--resolved-file", str(resolved_file)]
        return subprocess.run(argv, capture_output=True, text=True)

    def write_resolved(self, items):
        path = self.root / ".temp" / "forge" / "resolve-db-ids" / "located-x.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps({"items": items, "problems": []}, ensure_ascii=False),
            encoding="utf-8",
        )
        return path

    def test_success_exit_0_with_result_json(self):
        a = self.write("docs/rules/a.md")
        design = self.write("docs/specs/f/design/DES-001_x.md")
        proc = self.run_cli(
            {"tasks": [_task(design_id="DES-001", required_reading=[a])]}, "TASK-001"
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = json.loads(proc.stdout)
        self.assertEqual(out["status"], "ok")
        self.assertEqual(out["paths"], [a, design])

    def test_resolved_file_is_read_and_deleted(self):
        design = self.write("docs/specs/f/design/DES-001_x.md")
        req = self.write(REQ_DOC)
        resolved = self.write_resolved([_section_item("dl-aaa111", 5, 19)])
        proc = self.run_cli(
            {
                "tasks": [_task(design_id="DES-001")],
                "design_traceability": [_trace("DES-001", ["dl-aaa111"])],
                "requirements_traceability": [_req("dl-aaa111", "REQ-001 FNC-001")],
            },
            "TASK-001",
            resolved,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = json.loads(proc.stdout)
        self.assertEqual(out["paths"], [design, req])
        self.assertEqual(out["requirement_sections"][0]["label"], "REQ-001 FNC-001")
        self.assertEqual(out["problems"], [])
        self.assertFalse(resolved.exists())

    def test_unreadable_resolved_file_exit_1(self):
        self.write("docs/specs/f/design/DES-001_x.md")
        proc = self.run_cli(
            {"tasks": [_task(design_id="DES-001")]},
            "TASK-001",
            self.root / "absent.json",
        )
        self.assertEqual(proc.returncode, 1)
        self.assertTrue(json.loads(proc.stdout)["errors"])

    def test_malformed_resolved_file_exit_1_and_is_kept(self):
        self.write("docs/specs/f/design/DES-001_x.md")
        path = self.root / "resolved.json"
        path.write_text('{"results": []}', encoding="utf-8")
        proc = self.run_cli({"tasks": [_task(design_id="DES-001")]}, "TASK-001", path)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("items", json.loads(proc.stdout)["errors"][0])
        self.assertTrue(path.exists())

    def test_findings_still_exit_0(self):
        proc = self.run_cli(
            {"tasks": [_task(design_id="DES-009", required_reading=["nope.md"])]},
            "TASK-001",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = json.loads(proc.stdout)
        self.assertEqual(out["missing_paths"], ["nope.md"])
        self.assertEqual(out["design_lookup"]["status"], "not_found")

    def test_error_exit_1_with_errors_array(self):
        proc = self.run_cli({"tasks": [_task()]}, "TASK-999")
        self.assertEqual(proc.returncode, 1)
        out = json.loads(proc.stdout)
        self.assertEqual(out["status"], "error")
        self.assertIsInstance(out["errors"], list)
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
