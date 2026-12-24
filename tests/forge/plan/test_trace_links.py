#!/usr/bin/env python3
"""trace_links.py（要件・設計・計画の対応と漏れの候補）のテスト。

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
PROJECT_BASIC_DESIGN = "docs/specs/project/design/DES-001_basic.md"
OTHER_DESIGN = "docs/specs/g/design/DES-009_detail.md"


def _doc(spec_type, body):
    head = f"---\nspec_type: {spec_type}\n---\n\n" if spec_type else ""
    return head + body


class _Case(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        (self.root / ".doc_structure.yaml").write_text(DOC_STRUCTURE, encoding="utf-8")
        # spec_type を持たない要件定義書。要件でない節（概要）も数える
        self.write(
            REQ_DETAIL,
            _doc(
                None,
                "# 要件 dl-reqdoc\n\n## 概要 dl-reqovr\n\n## 機能 dl-reqfnc\n\n"
                "### FNC-001 A dl-reqaaa\n\n### FNC-002 B dl-reqbbb\n\n### FNC-003 C dl-reqccc\n",
            ),
        )
        self.detail()
        # 他の feature の要件の節は、feature f の母集団に入らない
        self.write(
            "docs/specs/g/requirements/REQ-009_detail.md",
            _doc("requirement_detail", "# 他 dl-othdoc\n\n## 他 dl-othsec\n"),
        )

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return rel

    def detail(self, x="", y="", z=""):
        """feature f の詳細設計の文書を、節 X・Y・Z の本文を指定して書く。"""
        return self.write(
            DES_DETAIL,
            _doc(
                None,
                f"# 詳細 dl-desdoc\n\n## X dl-desxxx\n\n{x}\n\n## Y dl-desyyy\n\n{y}\n\n"
                f"## Z dl-deszzz\n\n{z}\n",
            ),
        )

    def report(self, plan=None):
        return trace_links.report(str(self.root), "f", plan)


class PopulationTest(_Case):
    def test_requirement_sections_of_the_feature(self):
        result = self.report()
        self.assertEqual(
            [link["requirement_id"] for link in result["links"]],
            ["dl-reqovr", "dl-reqaaa", "dl-reqbbb", "dl-reqccc"],
        )
        self.assertNotIn("unclassified_documents", result)
        self.assertEqual(result["problems"], [])

    def test_spec_type_does_not_narrow_the_population(self):
        # 分けて書いた文書も、spec_type の値によらず、すべての葉の節を数える
        self.write(
            "docs/specs/f/requirements/REQ-003_split.md",
            _doc("requirement_detail", "# 分割 dl-spldoc\n\n## 分割 dl-splsec\n"),
        )
        result = self.report()
        self.assertIn("dl-splsec", [link["requirement_id"] for link in result["links"]])

    def test_section_that_is_not_a_requirement_is_a_candidate(self):
        # 概要は要件ではないが、候補として出る（片づけるのは呼び出し側の AI）
        self.detail(x="dl-reqaaa dl-reqbbb dl-reqccc")
        self.assertEqual(
            [s["id"] for s in self.report()["requirement_omissions"]], ["dl-reqovr"]
        )

    def test_heading_without_identifier_is_a_problem(self):
        self.write(REQ_DETAIL, _doc(None, "# 個別 dl-reqdoc\n\n## 名無し\n"))
        result = self.report()
        self.assertEqual(result["links"], [])
        self.assertIn("識別子がありません", result["problems"][0])

    def test_feature_without_requirements_is_a_problem(self):
        result = trace_links.report(str(self.root), "none")
        self.assertIn("要件定義書がありません", result["problems"][0])

    def test_explicit_fixed_paths_are_checked_without_unrelated_documents(self):
        fixed_requirements = "docs/specs/requirements/"
        fixed_designs = "docs/specs/design/"
        self.write(".doc_structure.yaml", DOC_STRUCTURE.replace("/**/", "/"))
        requirement = self.write(
            fixed_requirements + "REQ-002_detail.md", "## 対象 dl-reqaaa\n"
        )
        design = self.write(
            fixed_designs + "DES-002_detail.md", "## 対象 dl-desxxx\n\ndl-reqaaa\n"
        )
        self.write(fixed_requirements + "REQ-009_other.md", "## 別 dl-othsec\n")
        self.write(fixed_designs + "DES-009_other.md", "## 別 dl-othdes\n")

        result = trace_links.report(
            str(self.root), "f", {"tasks": []}, (requirement, self.root / design)
        )

        self.assertEqual([s["id"] for s in result["design_omissions"]], ["dl-desxxx"])
        self.assertEqual([s["id"] for s in result["plan_omissions"]], ["dl-reqaaa"])
        self.assertEqual(result["requirement_omissions"], [])
        self.assertEqual(result["problems"], [])

    def test_explicit_paths_do_not_expand_scope_to_other_named_features(self):
        result = trace_links.report(
            str(self.root),
            "f",
            scope_paths=("docs/specs/g/requirements/REQ-009_detail.md",),
        )
        self.assertNotIn(
            "dl-othsec", [link["requirement_id"] for link in result["links"]]
        )


class CommentFormHeadingTest(_Case):
    """見出しの識別子が、識別子だけを持つ HTML コメントの形（`<!-- dl-xxxxxx -->`）の文書。"""

    def setUp(self):
        super().setUp()
        self.write(
            REQ_DETAIL,
            _doc(
                None,
                "# 要件<!-- dl-reqdoc -->\n\n## 概要<!-- dl-reqovr -->\n\n"
                "## 機能 <!-- dl-reqfnc -->\n\n"
                "### FNC-001 A<!-- dl-reqaaa -->\n\n### FNC-002 B<!-- dl-reqbbb -->\n",
            ),
        )
        self.write(
            DES_DETAIL,
            _doc(
                None,
                "# 詳細<!-- dl-desdoc -->\n\n## X<!-- dl-desxxx -->\n\ndl-reqaaa\n\n"
                "## Y<!-- dl-desyyy -->\n\ndl-reqbbb\n",
            ),
        )

    def test_headings_are_read_and_links_are_found(self):
        result = self.report()
        self.assertEqual(result["problems"], [])
        self.assertEqual(
            result["links"],
            [
                {"requirement_id": "dl-reqovr", "design_section_ids": []},
                {"requirement_id": "dl-reqaaa", "design_section_ids": ["dl-desxxx"]},
                {"requirement_id": "dl-reqbbb", "design_section_ids": ["dl-desyyy"]},
            ],
        )

    def test_omissions_are_reported_with_the_heading_without_the_comment(self):
        self.assertEqual(
            self.report()["requirement_omissions"],
            [{"id": "dl-reqovr", "path": REQ_DETAIL, "heading": "概要"}],
        )


class RequirementToDesignTest(_Case):
    def test_requirement_omission(self):
        self.detail(x="A を実現する（dl-reqaaa）。", y="B を実現する（dl-reqbbb）。")
        result = self.report()
        self.assertEqual(
            result["requirement_omissions"],
            [
                {"id": "dl-reqovr", "path": REQ_DETAIL, "heading": "概要"},
                {"id": "dl-reqccc", "path": REQ_DETAIL, "heading": "FNC-003 C"},
            ],
        )
        self.assertEqual(
            result["links"][1],
            {"requirement_id": "dl-reqaaa", "design_section_ids": ["dl-desxxx"]},
        )
        self.assertIsNone(result["design_omissions"])
        self.assertIsNone(result["plan_omissions"])

    def test_mention_in_another_feature_design_counts(self):
        self.detail(x="dl-reqaaa dl-reqbbb")
        self.write(
            OTHER_DESIGN,
            _doc(
                "design_detail",
                "# 他 dl-gdesdc\n\n## 分割 dl-gdessc\n\n（dl-reqccc）\n",
            ),
        )
        result = self.report()
        self.assertEqual(
            [s["id"] for s in result["requirement_omissions"]], ["dl-reqovr"]
        )
        self.assertEqual(
            result["links"][3],
            {"requirement_id": "dl-reqccc", "design_section_ids": ["dl-gdessc"]},
        )

    def test_same_requirement_in_several_places_and_table_rows(self):
        self.detail(
            x="| 行 | 要件 |\n| -- | ---- |\n| 1 | dl-reqaaa |\n| 2 | dl-reqbbb |",
            z="- 箇条書きでも数える（dl-reqaaa・dl-reqccc）",
        )
        result = self.report()
        self.assertEqual(
            [s["id"] for s in result["requirement_omissions"]], ["dl-reqovr"]
        )
        self.assertEqual(
            result["links"][1]["design_section_ids"], ["dl-desxxx", "dl-deszzz"]
        )

    def test_headings_definitions_frontmatter_and_code_do_not_count(self):
        self.write(
            DES_DETAIL,
            "---\ndoc_link_id: dl-reqaaa\n---\n\n"
            "# 詳細 dl-desdoc\n\n## X dl-desxxx\n\n```\ndl-reqbbb\n```\n\n"
            '[ref]: ../requirements/REQ-002_detail.md "0000 dl-reqccc"\n',
        )
        result = self.report()
        self.assertEqual(
            [s["id"] for s in result["requirement_omissions"]],
            ["dl-reqovr", "dl-reqaaa", "dl-reqbbb", "dl-reqccc"],
        )

    def test_reference_link_labels_do_not_count(self):
        # 要件の中身に依拠するリンクは、要件を実現することの表明ではない
        self.detail(
            x="[REQ-002 §1][dl-reqaaa] が定めるとおり。[dl-reqbbb][] と [dl-reqccc] も参照する",
        )
        result = self.report()
        self.assertEqual(
            [s["id"] for s in result["requirement_omissions"]],
            ["dl-reqovr", "dl-reqaaa", "dl-reqbbb", "dl-reqccc"],
        )

    def test_project_basic_design_may_receive_a_requirement(self):
        self.detail(x="dl-reqaaa dl-reqbbb")
        self.write(
            PROJECT_BASIC_DESIGN,
            _doc(
                "design_basic",
                "# 基本 dl-desall\n\n## 構成 dl-desarc\n\n全体の構成で受ける（dl-reqccc）。\n",
            ),
        )
        self.assertEqual(
            [s["id"] for s in self.report()["requirement_omissions"]], ["dl-reqovr"]
        )

    def test_mention_outside_any_identified_section_is_a_problem(self):
        self.write(
            DES_DETAIL,
            "前置き dl-reqaaa\n\n# 詳細 dl-desdoc\n\n## X dl-desxxx\n",
        )
        result = self.report()
        self.assertIn(f"{DES_DETAIL}:1", result["problems"][0])


class DesignToRequirementTest(_Case):
    def test_section_without_requirement_is_a_candidate(self):
        self.detail(
            x="dl-reqaaa", y="共通の約束（要件を持たない）", z="dl-reqbbb dl-reqccc"
        )
        result = self.report()
        self.assertEqual(
            result["unsupported_design_sections"],
            [{"id": "dl-desyyy", "path": DES_DETAIL, "heading": "Y"}],
        )

    def test_requirement_of_another_feature_supports_the_section(self):
        self.detail(x="dl-reqaaa", y="dl-othsec", z="dl-reqbbb dl-reqccc")
        result = self.report()
        self.assertEqual(result["unsupported_design_sections"], [])
        self.assertEqual(result["unknown_identifiers"], [])

    def test_unknown_identifiers_are_problems(self):
        self.detail(x="dl-reqaaa dl-nosuch", y="dl-desxxx", z="dl-reqbbb dl-reqccc")
        result = self.report()
        self.assertEqual(
            [(u["id"], u["reason"]) for u in result["unknown_identifiers"]],
            [
                ("dl-nosuch", "not_found"),
                ("dl-desxxx", "not_requirement_section"),
            ],
        )
        self.assertEqual(result["unknown_identifiers"][0]["path"], DES_DETAIL)
        # 要件の節ではない識別子は、節を支えない
        self.assertEqual(
            [s["id"] for s in result["unsupported_design_sections"]], ["dl-desyyy"]
        )

    def test_requirement_section_with_children_supports_the_section(self):
        # 子の見出しを持つ要件定義書の節も、要件を指す直書きとして受け付ける
        self.detail(x="dl-reqaaa", y="dl-reqfnc", z="dl-reqbbb dl-reqccc")
        result = self.report()
        self.assertEqual(result["unknown_identifiers"], [])
        self.assertEqual(result["unsupported_design_sections"], [])

    def test_unknown_identifiers_of_other_features_are_not_reported(self):
        self.detail(x="dl-reqaaa", y="dl-reqbbb", z="dl-reqccc")
        self.write(
            OTHER_DESIGN,
            _doc("design_detail", "# 他 dl-gdesdc\n\n## 他 dl-gdessc\n\ndl-nosuch\n"),
        )
        self.assertEqual(self.report()["unknown_identifiers"], [])


class PlanTest(_Case):
    def test_design_and_plan_omissions_with_plan(self):
        self.detail(x="dl-reqaaa", y="dl-reqbbb")
        plan = {
            "tasks": [
                {"task_id": "TASK-001", "design_section_ids": ["dl-desxxx"]},
                {"task_id": "TASK-002", "design_section_ids": ["dl-deszzz"]},
            ]
        }
        result = self.report(plan)
        self.assertEqual([s["id"] for s in result["design_omissions"]], ["dl-desyyy"])
        # dl-reqbbb は設計の節 dl-desyyy に受けられているが、そのタスクが無い
        self.assertEqual([s["id"] for s in result["plan_omissions"]], ["dl-reqbbb"])
        # 設計漏れの候補の要件の節は、計画漏れに重ねない
        self.assertEqual(
            [s["id"] for s in result["requirement_omissions"]],
            ["dl-reqovr", "dl-reqccc"],
        )

    def test_no_omissions(self):
        self.detail(x="dl-reqovr dl-reqaaa", y="dl-reqbbb", z="dl-reqccc")
        plan = {
            "tasks": [
                {
                    "task_id": "TASK-001",
                    "design_section_ids": ["dl-desxxx", "dl-desyyy", "dl-deszzz"],
                }
            ]
        }
        result = self.report(plan)
        for key in (
            "requirement_omissions",
            "unsupported_design_sections",
            "unknown_identifiers",
            "design_omissions",
            "plan_omissions",
            "problems",
        ):
            self.assertEqual(result[key], [], key)


class CliTest(_Case):
    def run_cli(self, *argv):
        out = io.StringIO()
        with redirect_stdout(out):
            code = trace_links.run_cli(list(argv))
        return code, json.loads(out.getvalue())

    def test_report_with_plan(self):
        plan = self.root / "plan.json"
        plan.write_text(json.dumps({"tasks": []}), encoding="utf-8")
        code, report = self.run_cli(
            "report",
            "--feature",
            "f",
            "--project-root",
            str(self.root),
            "--plan-path",
            str(plan),
        )
        self.assertEqual(code, 0)
        self.assertEqual(report["status"], "ok")
        self.assertEqual(len(report["requirement_omissions"]), 4)
        self.assertEqual(len(report["design_omissions"]), 3)
        self.assertEqual(report["plan_omissions"], [])

    def test_unreadable_plan_is_an_error(self):
        code, payload = self.run_cli(
            "report",
            "--feature",
            "f",
            "--project-root",
            str(self.root),
            "--plan-path",
            str(self.root / "absent.json"),
        )
        self.assertEqual(code, 1)
        self.assertEqual(payload["status"], "error")

    def test_missing_doc_structure_is_an_error(self):
        (self.root / ".doc_structure.yaml").unlink()
        code, payload = self.run_cli(
            "report", "--feature", "f", "--project-root", str(self.root)
        )
        self.assertEqual(code, 1)
        self.assertEqual(payload["status"], "error")


if __name__ == "__main__":
    unittest.main()
