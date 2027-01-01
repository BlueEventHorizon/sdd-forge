#!/usr/bin/env python3
"""resolve_review_docs.py の契約テスト。

- 対象ごとに宣言の種別を引き、種別ごとに上乗せする文書を `review_target_types.md` から読む
  （`adr` は design、宣言に合わないパスは undetermined、`glossary` 等は none）
- `read` は共通の文書と、各対象の文書の和集合（重複なし）
- `conditional` は、ファイルを読んで見分ける結果で上乗せする文書（uxui・code）。該当する対象が無ければ持たない
- 失敗は終了コード 1 と `errors`、引数の誤りは 2
"""

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests import REPO_ROOT

SCRIPT = (
    REPO_ROOT / "plugins" / "forge" / "scripts" / "review" / "resolve_review_docs.py"
)

_spec = importlib.util.spec_from_file_location("resolve_review_docs", SCRIPT)
resolve_review_docs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(resolve_review_docs)

DESIGN = (
    REPO_ROOT / "docs/specs/start-implement/design/DES-088_start_implement_design.md"
)
REQUIREMENT = (
    REPO_ROOT
    / "docs/specs/start-implement/requirements/REQ-034_start_implement_spec.md"
)
ADR = (
    REPO_ROOT
    / "docs/specs/review-split-execution/adr/ADR-095_review_split_execution.md"
)
# 種別はパスの宣言で決まり、計画書の実在や内容には依存しない。
PLAN = REPO_ROOT / "docs/specs/sample/plan/sample_plan.json"
CODE = REPO_ROOT / "plugins/forge/scripts/review/review_common.py"

COMMON = [
    "review_criteria_generic.md",
    "review_priorities_spec.md",
    "scope_proportionality_spec.md",
    "error_classification_spec.md",
]

# 種別ごとに上乗せする文書（観点文書と内蔵規範）
PER_KIND = {
    "code": {
        "review_criteria_code.md",
        "deterministic_generation_spec.md",
        "forge_anti_patterns.md",
    },
    "requirement": {
        "review_criteria_requirement.md",
        "requirement_principles_spec.md",
        "requirement_format.md",
        "spec_design_boundary_spec.md",
        "spec_priorities_spec.md",
        "additive_development_spec.md",
        "frontmatter_format.md",
        "document_style_guide.md",
    },
    "design": {
        "review_criteria_design.md",
        "spec_design_boundary_spec.md",
        "design_principles_spec.md",
        "design_method.md",
        "additive_development_spec.md",
        "frontmatter_format.md",
        "adr_format.md",
        "adr_principles_spec.md",
        "document_style_guide.md",
        "deterministic_generation_spec.md",
        "spec_priorities_spec.md",
    },
    "plan": {
        "review_criteria_plan.md",
        "plan_principles_spec.md",
        "additive_development_spec.md",
        "frontmatter_format.md",
        "spec_priorities_spec.md",
    },
    "uxui": {
        "review_criteria_uxui.md",
        "document_style_guide.md",
        "spec_priorities_spec.md",
    },
}


def run(root, *paths):
    argv = [sys.executable, str(SCRIPT), str(root)]
    if paths:
        argv += ["--paths", *[str(p) for p in paths]]
    completed = subprocess.run(argv, capture_output=True, text=True)
    payload = json.loads(completed.stdout) if completed.stdout.strip() else None
    return completed.returncode, payload


def names(paths):
    return [Path(p).name for p in paths]


class ResolveReviewDocsTest(unittest.TestCase):
    def test_common_documents_are_the_four(self):
        code, payload = run(REPO_ROOT, DESIGN)
        self.assertEqual(code, 0, payload)
        self.assertEqual(names(payload["common"]), COMMON)
        for path in payload["common"]:
            self.assertTrue(Path(path).is_absolute())
            self.assertTrue(Path(path).is_file())

    def test_kind_is_decided_from_the_declaration(self):
        code, payload = run(REPO_ROOT, REQUIREMENT, DESIGN, ADR, PLAN, CODE)
        self.assertEqual(code, 0, payload)
        kinds = {Path(i["path"]).name: i["kind"] for i in payload["items"]}
        self.assertEqual(kinds[REQUIREMENT.name], "requirement")
        self.assertEqual(kinds[DESIGN.name], "design")
        self.assertEqual(kinds[ADR.name], "design")  # adr は design として扱う
        self.assertEqual(kinds[PLAN.name], "plan")
        self.assertEqual(kinds[CODE.name], "undetermined")
        doc_types = {Path(i["path"]).name: i["doc_type"] for i in payload["items"]}
        self.assertEqual(doc_types[ADR.name], "adr")  # 宣言の値はそのまま返す
        self.assertIsNone(doc_types[CODE.name])

    def test_documents_per_kind_come_from_review_target_types(self):
        code, payload = run(REPO_ROOT, REQUIREMENT, DESIGN, PLAN)
        self.assertEqual(code, 0, payload)
        docs = {Path(i["path"]).name: names(i["docs"]) for i in payload["items"]}
        self.assertEqual(docs[REQUIREMENT.name][0], "review_criteria_requirement.md")
        self.assertIn("requirement_principles_spec.md", docs[REQUIREMENT.name])
        self.assertEqual(docs[DESIGN.name][0], "review_criteria_design.md")
        self.assertIn("design_principles_spec.md", docs[DESIGN.name])
        self.assertEqual(docs[PLAN.name][0], "review_criteria_plan.md")
        self.assertIn("plan_principles_spec.md", docs[PLAN.name])

    def test_review_target_types_lists_every_document_of_each_kind(self):
        """実物の一覧から、どの種別の文書も欠けていない（文書の実在は、読むときに確かめられる）。"""
        path = resolve_review_docs.TARGET_TYPES
        _, kinds = resolve_review_docs.parse_target_types(
            path.read_text(encoding="utf-8"), path.parent
        )
        self.assertEqual(
            {kind: set(names(docs)) for kind, docs in kinds.items()}, PER_KIND
        )

    def test_read_is_the_union_of_common_and_item_documents_without_duplicates(self):
        code, payload = run(REPO_ROOT, REQUIREMENT, DESIGN, ADR)
        self.assertEqual(code, 0, payload)
        read = payload["read"]
        self.assertEqual(len(read), len(set(read)))
        self.assertEqual(read[: len(COMMON)], payload["common"])
        expected = set(payload["common"])
        for item in payload["items"]:
            expected.update(item["docs"])
        self.assertEqual(set(read), expected)

    def test_conditional_documents_follow_the_kinds_present(self):
        code, payload = run(REPO_ROOT, PLAN)
        self.assertEqual(code, 0, payload)
        self.assertEqual(payload["conditional"], {})

        code, payload = run(REPO_ROOT, DESIGN)
        self.assertEqual(code, 0, payload)
        self.assertEqual(list(payload["conditional"]), ["uxui"])
        self.assertIn("review_criteria_uxui.md", names(payload["conditional"]["uxui"]))
        self.assertTrue(set(payload["conditional"]["uxui"]).isdisjoint(payload["read"]))

        code, payload = run(REPO_ROOT, CODE)
        self.assertEqual(code, 0, payload)
        self.assertEqual(list(payload["conditional"]), ["code"])
        self.assertIn("review_criteria_code.md", names(payload["conditional"]["code"]))
        self.assertEqual(payload["read"], payload["common"])

    def test_undeclared_path_is_undetermined_and_not_an_error(self):
        code, payload = run(REPO_ROOT, REPO_ROOT / "README.md")
        self.assertEqual(code, 0, payload)
        self.assertEqual(payload["items"][0]["kind"], "undetermined")
        self.assertEqual(payload["items"][0]["docs"], [])

    def test_missing_project_root_fails_with_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, payload = run(Path(tmp) / "none", DESIGN)
        self.assertEqual(code, 1)
        self.assertTrue(payload["errors"])

    def test_missing_doc_structure_fails_with_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, payload = run(tmp, DESIGN)
        self.assertEqual(code, 1)
        self.assertTrue(payload["errors"])

    def test_no_paths_is_an_argument_error(self):
        code, _ = run(REPO_ROOT)
        self.assertEqual(code, 2)


class ParseTargetTypesTest(unittest.TestCase):
    def _write(self, tmp, name):
        path = Path(tmp) / name
        path.write_text("# x\n", encoding="utf-8")
        return path

    def test_undefined_label_is_an_error(self):
        text = "## 2. 共通\n\n| 文書 | 役割 |\n| - | - |\n| [a][missing] | x |\n"
        with self.assertRaises(resolve_review_docs.ResolveError):
            resolve_review_docs.parse_target_types(text, Path("."))

    def test_missing_document_is_an_error(self):
        text = "## 2. 共通\n\n| [a][a] | x |\n\n[a]: nothing.md\n"
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(resolve_review_docs.ResolveError):
                resolve_review_docs.parse_target_types(text, Path(tmp))

    def test_kind_without_documents_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._write(tmp, "a.md")
            text = "## 2. 共通\n\n| [a][a] | x |\n\n[a]: a.md\n"
            with self.assertRaises(resolve_review_docs.ResolveError):
                resolve_review_docs.parse_target_types(text, Path(tmp))


if __name__ == "__main__":
    unittest.main()
