#!/usr/bin/env python3
"""spec_type.py（文書の種別の読み取りと、組になる基本の文書の探索）のテスト。

実行:
  python3 -m unittest tests.forge.doc_structure.test_spec_type -v
"""

import sys
import tempfile
import unittest
from pathlib import Path

from tests import REPO_ROOT

sys.path.insert(0, str(REPO_ROOT / "plugins" / "forge" / "scripts" / "doc_structure"))
import spec_type  # noqa: E402
from resolve_doc_structure import parse_config  # noqa: E402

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


class _Case(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.config = parse_config(DOC_STRUCTURE)

    def write(self, rel, value=None, raw=None):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if raw is None:
            raw = (f"---\nspec_type: {value}\n---\n" if value else "") + "# x\n"
        path.write_text(raw, encoding="utf-8")
        return rel


class ReadSpecTypeTest(_Case):
    def test_value(self):
        for value in sorted(spec_type.VALUES):
            with self.subTest(value=value):
                path = self.write("a.md", value)
                self.assertEqual(
                    spec_type.read_spec_type(self.root / path), (value, None)
                )

    def test_quoted_value(self):
        path = self.write("a.md", raw='---\nspec_type: "design_basic"\n---\n')
        self.assertEqual(
            spec_type.read_spec_type(self.root / path), ("design_basic", None)
        )

    def test_without_spec_type(self):
        for raw in ("# x\n", "---\ndoc_link_id: dl-x\n---\n# x\n"):
            with self.subTest(raw=raw):
                path = self.write("a.md", raw=raw)
                self.assertEqual(
                    spec_type.read_spec_type(self.root / path), (None, None)
                )

    def test_problems(self):
        for raw, fragment in (
            ("---\nspec_type: design_basic\n", "終端"),
            ("---\nspec_type: a\nspec_type: b\n---\n", "2 回"),
            ("---\nspec_type: design\n---\n", "値域"),
        ):
            with self.subTest(raw=raw):
                path = self.write("a.md", raw=raw)
                value, problem = spec_type.read_spec_type(self.root / path)
                self.assertIsNone(value)
                self.assertIn(fragment, problem)

    def test_unreadable(self):
        value, problem = spec_type.read_spec_type(self.root / "absent.md")
        self.assertIsNone(value)
        self.assertIn("読めません", problem)


class BasicDocumentsTest(_Case):
    def test_basic_documents_of_the_same_feature_and_kind(self):
        detail = self.write("docs/specs/f/design/DES-001_detail.md")
        basic_a = self.write("docs/specs/f/design/DES-002_basic.md", "design_basic")
        basic_b = self.write("docs/specs/f/design/DES-003_basic.md", "design_basic")
        self.write("docs/specs/g/design/DES-004_basic.md", "design_basic")
        self.write("docs/specs/f/requirements/REQ-001_basic.md", "requirement_basic")
        found, problems = spec_type.basic_documents(
            self.config, str(self.root), detail, "design"
        )
        self.assertEqual(problems, [])
        self.assertEqual(found, [basic_a, basic_b])

    def test_basic_document_itself_is_not_paired(self):
        basic = self.write("docs/specs/f/design/DES-002_basic.md", "design_basic")
        self.assertEqual(
            spec_type.basic_documents(self.config, str(self.root), basic, "design"),
            ([], []),
        )

    def test_no_basic_document_is_not_a_problem(self):
        detail = self.write("docs/specs/f/requirements/REQ-001_detail.md")
        self.assertEqual(
            spec_type.basic_documents(
                self.config, str(self.root), detail, "requirement"
            ),
            ([], []),
        )

    def test_value_of_the_other_kind_is_a_problem(self):
        detail = self.write("docs/specs/f/design/DES-001_detail.md")
        self.write("docs/specs/f/design/DES-002_x.md", "requirement_basic")
        found, problems = spec_type.basic_documents(
            self.config, str(self.root), detail, "design"
        )
        self.assertEqual(found, [])
        self.assertIn("design の文書の値ではありません", problems[0])

    def test_path_outside_the_declared_places_is_a_problem(self):
        found, problems = spec_type.basic_documents(
            self.config, str(self.root), "docs/other/x.md", "design"
        )
        self.assertEqual(found, [])
        self.assertIn("feature を求められません", problems[0])


if __name__ == "__main__":
    unittest.main()
