"""start-implement の SKILL.md の契約テスト。

レビューの観点の文書を求める script の呼び方を、書かれたとおりに実行し、引数が合うことと、
対象の種別に応じた観点の文書が返ることを確かめる。
"""

import tempfile
import unittest
from pathlib import Path

from tests.forge.documented_commands import (
    PLUGIN_ROOT,
    CommandRunner,
    documented_lines,
)

SKILL_PATH = PLUGIN_ROOT / "skills" / "start-implement" / "SKILL.md"

DOC_STRUCTURE = """\
# doc_structure_version: 3.0

specs:
  root_dirs:
    - "docs/specs/**/design/"
  doc_types_map:
    "docs/specs/**/design/": design
  patterns:
    target_glob: "**/*.md"
    exclude: []
"""

CODE = "src/app.py"
DESIGN = "docs/specs/sample/design/DES-001_sample.md"


class ResolveReviewDocsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        text = SKILL_PATH.read_text(encoding="utf-8")
        cls.lines = [
            line for line in documented_lines(text) if "resolve_review_docs.py" in line
        ]

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.runner = CommandRunner(Path(tmp.name).resolve(), "start-implement")

    def resolve(self, *paths):
        self.assertEqual(len(self.lines), 1)
        return self.runner.run(
            self.lines[0], {"対象のパス（空白区切り）": " ".join(paths)}
        )

    def declare_documents(self):
        (self.runner.root / ".doc_structure.yaml").write_text(
            DOC_STRUCTURE, encoding="utf-8"
        )

    def assert_has_document(self, name, paths):
        found = [path for path in paths if Path(path).name == name]
        self.assertEqual(len(found), 1, paths)
        self.assertTrue(Path(found[0]).is_file())

    def test_code_gets_the_code_criteria(self):
        self.declare_documents()
        code, payload, stderr = self.resolve(CODE)
        self.assertEqual(code, 0, f"{payload}{stderr}")
        self.assertEqual(payload["items"][0]["kind"], "undetermined")
        self.assert_has_document(
            "review_criteria_code.md", payload["conditional"]["code"]
        )

    def test_design_gets_the_design_criteria(self):
        self.declare_documents()
        code, payload, stderr = self.resolve(DESIGN)
        self.assertEqual(code, 0, f"{payload}{stderr}")
        self.assertEqual(payload["items"][0]["kind"], "design")
        self.assert_has_document("review_criteria_design.md", payload["read"])
        self.assert_has_document(
            "review_criteria_uxui.md", payload["conditional"]["uxui"]
        )

    def test_all_targets_are_passed_in_one_call(self):
        self.declare_documents()
        code, payload, stderr = self.resolve(CODE, DESIGN)
        self.assertEqual(code, 0, f"{payload}{stderr}")
        self.assertEqual([item["path"] for item in payload["items"]], [CODE, DESIGN])
        self.assert_has_document("review_criteria_design.md", payload["read"])
        self.assert_has_document(
            "review_criteria_code.md", payload["conditional"]["code"]
        )

    def test_failure_returns_errors(self):
        code, payload, _ = self.resolve(CODE)  # .doc_structure.yaml が無い
        self.assertEqual(code, 1)
        self.assertTrue(payload["errors"])


if __name__ == "__main__":
    unittest.main()
