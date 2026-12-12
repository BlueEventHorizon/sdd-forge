#!/usr/bin/env python3
"""trace_links.py（要件・設計・計画の対応と漏れ）のテスト。

実行:
  python3 -m unittest tests.forge.plan.test_trace_links -v
"""

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from tests import REPO_ROOT

sys.path.insert(0, str(REPO_ROOT / "plugins" / "forge" / "scripts" / "plan"))
import trace_links  # noqa: E402

DOC_STRUCTURE = """\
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

REQ_DETAIL = "docs/specs/f/requirements/REQ-002_detail.md"
DES_DETAIL = "docs/specs/f/design/DES-002_detail.md"
DES_BASIC = "docs/specs/f/design/DES-001_basic.md"


def _doc(spec_type, body):
    head = f"---\nspec_type: {spec_type}\n---\n\n" if spec_type else ""
    return head + body


class _Case(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        (self.root / ".doc_structure.yaml").write_text(DOC_STRUCTURE, encoding="utf-8")
        self.write(
            "docs/specs/f/requirements/REQ-001_basic.md",
            _doc("requirement_basic", "# 全体 dl-reqall\n\n## 概要 dl-reqovr\n"),
        )
        self.write(
            REQ_DETAIL,
            _doc(
                "requirement_detail",
                "# 個別 dl-reqdoc\n\n## 機能 dl-reqfnc\n\n### FNC-001 A dl-reqaaa\n\n"
                "### FNC-002 B dl-reqbbb\n\n### FNC-003 C dl-reqccc\n",
            ),
        )
        self.write(
            DES_BASIC, _doc("design_basic", "# 基本 dl-desall\n\n## 構成 dl-desarc\n")
        )
        self.write(
            DES_DETAIL,
            _doc(
                "design_detail",
                "# 詳細 dl-desdoc\n\n## X dl-desxxx\n\n## Y dl-desyyy\n\n## Z dl-deszzz\n",
            ),
        )
        # 他の feature の文書は数えない
        self.write(
            "docs/specs/g/requirements/REQ-009_detail.md",
            _doc("requirement_detail", "# 他 dl-othdoc\n\n## 他 dl-othsec\n"),
        )

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return rel

    def referrers(self, table):
        path = self.root / "referrers.json"
        path.write_text(
            json.dumps(
                {"referrers": [{"dlid": k, "sites": v} for k, v in table.items()]}
            ),
            encoding="utf-8",
        )
        return path

    @staticmethod
    def site(path, section_id, line=10):
        return {
            "path": path,
            "line": line,
            "doc_link_id": "dl-x",
            "section_id": section_id,
            "heading_line": 1,
        }


class TargetsTest(_Case):
    def test_leaf_sections_of_requirement_detail_documents_of_the_feature(self):
        result = trace_links.targets(str(self.root), "f")
        self.assertEqual(
            result["requirement_section_ids"], ["dl-reqaaa", "dl-reqbbb", "dl-reqccc"]
        )
        self.assertEqual(result["unclassified_documents"], [])
        self.assertEqual(result["problems"], [])

    def test_document_without_spec_type_is_reported_not_counted(self):
        old = self.write(
            "docs/specs/f/requirements/REQ-003_old.md",
            "# 旧 dl-olddoc\n\n## 旧 dl-oldsec\n",
        )
        result = trace_links.targets(str(self.root), "f")
        self.assertNotIn("dl-oldsec", result["requirement_section_ids"])
        self.assertEqual(result["unclassified_documents"], [old])

    def test_heading_without_identifier_is_a_problem(self):
        self.write(
            REQ_DETAIL, _doc("requirement_detail", "# 個別 dl-reqdoc\n\n## 名無し\n")
        )
        result = trace_links.targets(str(self.root), "f")
        self.assertEqual(result["requirement_section_ids"], [])
        self.assertIn("識別子がありません", result["problems"][0])

    def test_feature_without_requirements_is_a_problem(self):
        result = trace_links.targets(str(self.root), "none")
        self.assertIn("要件定義書がありません", result["problems"][0])


class ReportTest(_Case):
    def table(self):
        return {
            "dl-reqaaa": [self.site(DES_DETAIL, "dl-desxxx")],
            "dl-reqbbb": [self.site(DES_DETAIL, "dl-desyyy")],
            "dl-reqccc": [],
        }

    def test_requirement_omission_without_plan(self):
        result = trace_links.report(str(self.root), "f", self.referrers(self.table()))
        self.assertEqual(
            [s["id"] for s in result["requirement_omissions"]], ["dl-reqccc"]
        )
        self.assertEqual(
            result["requirement_omissions"][0],
            {"id": "dl-reqccc", "path": REQ_DETAIL, "heading": "FNC-003 C"},
        )
        self.assertIsNone(result["design_omissions"])
        self.assertIsNone(result["plan_omissions"])
        self.assertEqual(
            result["links"][0],
            {"requirement_id": "dl-reqaaa", "design_section_ids": ["dl-desxxx"]},
        )

    def test_reference_outside_the_feature_design_is_not_a_link(self):
        table = self.table()
        table["dl-reqccc"] = [
            self.site("docs/specs/g/design/DES-009.md", "dl-othdes"),
            self.site(REQ_DETAIL, "dl-reqaaa"),
        ]
        result = trace_links.report(str(self.root), "f", self.referrers(table))
        self.assertEqual(
            [s["id"] for s in result["requirement_omissions"]], ["dl-reqccc"]
        )

    def test_basic_design_section_may_receive_a_requirement(self):
        table = self.table()
        table["dl-reqccc"] = [self.site(DES_BASIC, "dl-desarc")]
        result = trace_links.report(str(self.root), "f", self.referrers(table))
        self.assertEqual(result["requirement_omissions"], [])

    def test_design_and_plan_omissions_with_plan(self):
        plan = {
            "tasks": [
                {"task_id": "TASK-001", "design_section_ids": ["dl-desxxx"]},
                {"task_id": "TASK-002", "design_section_ids": ["dl-deszzz"]},
            ]
        }
        result = trace_links.report(
            str(self.root), "f", self.referrers(self.table()), plan
        )
        self.assertEqual([s["id"] for s in result["design_omissions"]], ["dl-desyyy"])
        # dl-reqbbb は設計の節 dl-desyyy に受けられているが、そのタスクが無い
        self.assertEqual([s["id"] for s in result["plan_omissions"]], ["dl-reqbbb"])
        # 要件漏れの節は計画漏れに重ねない
        self.assertEqual(
            [s["id"] for s in result["requirement_omissions"]], ["dl-reqccc"]
        )

    def test_no_omissions(self):
        table = self.table()
        table["dl-reqccc"] = [self.site(DES_DETAIL, "dl-deszzz")]
        plan = {
            "tasks": [
                {
                    "task_id": "TASK-001",
                    "design_section_ids": ["dl-desxxx", "dl-desyyy", "dl-deszzz"],
                }
            ]
        }
        result = trace_links.report(str(self.root), "f", self.referrers(table), plan)
        self.assertEqual(result["requirement_omissions"], [])
        self.assertEqual(result["design_omissions"], [])
        self.assertEqual(result["plan_omissions"], [])
        self.assertEqual(result["problems"], [])

    def test_site_without_section_identifier_is_a_problem(self):
        table = self.table()
        table["dl-reqccc"] = [self.site(DES_DETAIL, None, line=7)]
        result = trace_links.report(str(self.root), "f", self.referrers(table))
        self.assertIn(f"{DES_DETAIL}:7", result["problems"][0])
        self.assertEqual(
            [s["id"] for s in result["requirement_omissions"]], ["dl-reqccc"]
        )

    def test_referrers_for_other_identifiers_are_rejected(self):
        table = self.table()
        table.pop("dl-reqccc")
        with self.assertRaisesRegex(trace_links.TraceError, "一致しません"):
            trace_links.report(str(self.root), "f", self.referrers(table))

    def test_unreadable_referrers_file_is_rejected(self):
        with self.assertRaisesRegex(trace_links.TraceError, "読めません"):
            trace_links.report(str(self.root), "f", self.root / "absent.json")
        broken = self.root / "broken.json"
        broken.write_text('{"referrers": [{"dlid": 1}]}', encoding="utf-8")
        with self.assertRaisesRegex(trace_links.TraceError, "referrers 配列"):
            trace_links.report(str(self.root), "f", broken)


class CliTest(_Case):
    def run_cli(self, *argv):
        out = io.StringIO()
        with redirect_stdout(out):
            code = trace_links.run_cli(list(argv))
        return code, json.loads(out.getvalue())

    def test_targets_then_report(self):
        code, targets = self.run_cli(
            "targets", "--feature", "f", "--project-root", str(self.root)
        )
        self.assertEqual(code, 0)
        self.assertEqual(targets["status"], "ok")
        table = {dlid: [] for dlid in targets["requirement_section_ids"]}
        plan = self.root / "plan.json"
        plan.write_text(json.dumps({"tasks": []}), encoding="utf-8")
        code, report = self.run_cli(
            "report",
            "--feature",
            "f",
            "--project-root",
            str(self.root),
            "--referrers-file",
            str(self.referrers(table)),
            "--plan-path",
            str(plan),
        )
        self.assertEqual(code, 0)
        self.assertEqual(len(report["requirement_omissions"]), 3)
        self.assertEqual(len(report["design_omissions"]), 3)
        self.assertEqual(report["plan_omissions"], [])

    def test_error_exit(self):
        code, payload = self.run_cli(
            "report",
            "--feature",
            "f",
            "--project-root",
            str(self.root),
            "--referrers-file",
            str(self.root / "absent.json"),
        )
        self.assertEqual(code, 1)
        self.assertEqual(payload["status"], "error")

    def test_missing_doc_structure_is_an_error(self):
        (self.root / ".doc_structure.yaml").unlink()
        code, payload = self.run_cli(
            "targets", "--feature", "f", "--project-root", str(self.root)
        )
        self.assertEqual(code, 1)
        self.assertEqual(payload["status"], "error")


if __name__ == "__main__":
    unittest.main()
