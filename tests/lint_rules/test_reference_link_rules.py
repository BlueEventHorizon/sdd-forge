#!/usr/bin/env python3
"""リファレンスリンクの定義の検査ロジック（`lint/reference_link_rules.py`）の単体テスト。

合成した文書で、検査そのものが働くことを確かめる
（実ファイルに違反が 0 件でも空振りしないことの担保）。

実行:
  python3 -m unittest tests.lint_rules.test_reference_link_rules -v
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from lint.adr_rules import undefined_reference_labels
from lint.reference_link_rules import joined_definitions

SEPARATE = """\
# 文書

本文は [甲][a] と [乙][b] を参照する。

[a]: a.md#x "0123456789ab dl-aaaaaa"
[b]: b.md "ba9876543210 dl-bbbbbb"
"""

JOINED = """\
# 文書

本文は [甲][a] と [乙][b] を参照する。

[a]: a.md#x "0123456789ab dl-aaaaaa"[b]: b.md "ba9876543210 dl-bbbbbb"
"""


class TestJoinedDefinitions(unittest.TestCase):
    def _write(self, text: str) -> Path:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = Path(directory.name) / "doc.md"
        path.write_text(text, encoding="utf-8")
        return path

    def test_separate_lines_pass(self):
        self.assertEqual(joined_definitions(self._write(SEPARATE)), [])

    def test_joined_line_is_reported_with_its_line_number(self):
        found = joined_definitions(self._write(JOINED))
        self.assertEqual([lineno for lineno, _ in found], [5])

    def test_joined_without_title_is_reported(self):
        found = joined_definitions(self._write("[a]: a.md[b]: b.md\n"))
        self.assertEqual([lineno for lineno, _ in found], [1])

    def test_definition_syntax_in_code_is_ignored(self):
        text = "説明: `[a]: a.md [b]: b.md`\n\n```\n[a]: a.md[b]: b.md\n```\n"
        self.assertEqual(joined_definitions(self._write(text)), [])

    def test_definition_mentioned_in_prose_is_ignored(self):
        text = "定義は [a]: a.md の形で書く。次も [b]: b.md の形で書く。\n"
        self.assertEqual(joined_definitions(self._write(text)), [])

    def test_joined_line_leaves_its_references_undefined(self):
        """つながった行は、もう一方の検査（定義の無いラベル）でも検出される。"""
        labels = [label for _, label in undefined_reference_labels(self._write(JOINED))]
        self.assertEqual(labels, ["b"])


if __name__ == "__main__":
    unittest.main()
