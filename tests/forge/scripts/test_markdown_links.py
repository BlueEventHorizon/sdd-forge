#!/usr/bin/env python3
"""markdown_links.py（リファレンスリンクから参照先の識別子を求める共通部品）のテスト。

実行:
  python3 -m unittest tests.forge.scripts.test_markdown_links -v
"""

import sys
import unittest

from tests import REPO_ROOT

sys.path.insert(0, str(REPO_ROOT / "plugins" / "forge" / "scripts"))
import markdown_links as ml  # noqa: E402

DOC = """# 設計 dl-top
## 節 A dl-aaa
[REQ-001 §1][dl-req001] と [規範][Rule] と [dl-req002][] を参照する。
[識別子の無い定義][plain] と [定義の無いラベル][nothing]。
```
[コードの中][dl-req009]
```
## 節 B dl-bbb
[REQ-001 §3][dl-req003]

[dl-req001]: ../requirements/REQ-001.md#a "0123abcd dl-req001"
[dl-req002]: ../requirements/REQ-001.md#b "0123abcd dl-req002"
[dl-req003]: ../requirements/REQ-001.md#c "0123abcd dl-req003"
[dl-req009]: ../requirements/REQ-001.md#z "0123abcd dl-req009"
[rule]: ../../rules/rule.md "89abcdef DLID-rule00000001"
[plain]: ../other.md "ただの title"
""".splitlines()


class DefinitionsTest(unittest.TestCase):
    def test_only_definitions_whose_title_ends_with_an_identifier(self):
        table = ml.definitions(DOC)
        self.assertEqual(table["rule"], "DLID-rule00000001")
        self.assertNotIn("plain", table)

    def test_titles_without_a_content_hash(self):
        """内容ハッシュの無い title も、識別子を持つ参照である（短い形式と長い形式）。"""
        lines = [
            '[short]: x.md#a "dl-7k3m2x"',
            '[long]: y.md "DLID-7k3m2x9p4q1r"',
            '[text]: z.md "設計の方針 dl-9p2r5v"',
        ]
        self.assertEqual(
            ml.definitions(lines),
            {"short": "dl-7k3m2x", "long": "DLID-7k3m2x9p4q1r", "text": "dl-9p2r5v"},
        )

    def test_ordinary_one_word_titles_are_not_identifiers(self):
        lines = ['[a]: x.md "概要"', '[b]: y.md "overview"', '[c]: z.md "dl-short"']
        self.assertEqual(ml.definitions(lines), {})

    def test_first_definition_wins(self):
        lines = [
            '[a]: x.md "0123 dl-first1"',
            '[A]: y.md "0123 dl-second"',
        ]
        self.assertEqual(ml.definitions(lines), {"a": "dl-first1"})

    def test_definitions_in_code_blocks_are_ignored(self):
        lines = ["```", '[a]: x.md "0123 dl-first1"', "```"]
        self.assertEqual(ml.definitions(lines), {})


class ReferencedIdentifiersTest(unittest.TestCase):
    def test_links_used_in_the_range_in_order(self):
        # 節 A は 2〜7 行目（添字 1〜6）
        self.assertEqual(
            ml.referenced_identifiers(DOC, 1, 7),
            ["dl-req001", "DLID-rule00000001", "dl-req002"],
        )

    def test_links_outside_the_range_are_not_returned(self):
        self.assertEqual(ml.referenced_identifiers(DOC, 7, 9), ["dl-req003"])

    def test_definition_lines_in_the_range_are_not_uses(self):
        self.assertEqual(ml.referenced_identifiers(DOC, 9, len(DOC)), [])

    def test_range_starting_inside_a_code_block(self):
        """範囲の開始が開いたコードブロックの中でも、その中のリンクは数えない。"""
        self.assertEqual(ml.referenced_identifiers(DOC, 5, 7), [])


if __name__ == "__main__":
    unittest.main()
