#!/usr/bin/env python3
"""markdown_sections.py（見出しと節の範囲を求める共通部品）のテスト。

実行:
  python3 -m unittest tests.forge.scripts.test_markdown_sections -v
"""

import importlib.util
import unittest

from tests import REPO_ROOT

_PATH = REPO_ROOT / "plugins" / "forge" / "scripts" / "markdown_sections.py"
_SPEC = importlib.util.spec_from_file_location("markdown_sections", _PATH)
ms = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(ms)

DOC = """---
doc_link_id: dl-doc001
---

# Foo 要件定義書 dl-title1

## 機能要件 dl-fnc000

### FNC-001: Foo を作る dl-fnc001

本文 1

#### 補足 dl-sub001

補足の本文

### FNC-002: Bar を作る [MANDATORY] dl-fnc002

```markdown
### FNC-999: コードブロックの中 dl-fake99
```

本文 2

## 非機能要件 dl-nfr000
""".splitlines()


def _by_text(lines, text):
    return [s for s in ms.sections(lines) if s.text == text]


class SectionsTest(unittest.TestCase):
    def test_section_runs_to_next_heading_of_same_or_higher_level(self):
        found = _by_text(DOC, "FNC-001: Foo を作る dl-fnc001")
        self.assertEqual(len(found), 1)
        section = found[0]
        self.assertEqual(section.level, 3)
        # 小節（####）を含み、次の ### の手前で終わる
        self.assertEqual(
            DOC[section.end], "### FNC-002: Bar を作る [MANDATORY] dl-fnc002"
        )
        self.assertEqual(section.start_line, section.start + 1)
        self.assertEqual(section.end_line, section.end)

    def test_last_section_runs_to_end_of_document(self):
        section = _by_text(DOC, "非機能要件 dl-nfr000")[0]
        self.assertEqual(section.end, len(DOC))

    def test_heading_in_code_block_is_not_a_heading(self):
        self.assertEqual(_by_text(DOC, "FNC-999: コードブロックの中 dl-fake99"), [])

    def test_code_block_does_not_end_a_section(self):
        section = _by_text(DOC, "FNC-002: Bar を作る [MANDATORY] dl-fnc002")[0]
        self.assertEqual(DOC[section.end], "## 非機能要件 dl-nfr000")

    def test_frontmatter_delimiter_is_not_a_heading(self):
        self.assertEqual(ms.sections(DOC)[0].text, "Foo 要件定義書 dl-title1")

    def test_heading_text_strips_hashes_and_surrounding_spaces(self):
        self.assertEqual([s.text for s in ms.sections(["##   A b  "])], ["A b"])

    def test_atx_indentation_preserves_sections_and_ignores_code_indentation(self):
        lines = [
            "  ## A dl-sec001",
            "    ## code",
            "\t## code",
            "   ### Child dl-sec002",
            "本文 dl-req001",
            " ## B dl-sec003",
        ]
        sections = ms.sections(lines)
        self.assertEqual(
            [(s.identifier, s.start_line, s.end_line) for s in sections],
            [("dl-sec001", 1, 5), ("dl-sec002", 4, 5), ("dl-sec003", 6, 6)],
        )
        self.assertEqual(ms.direct_identifiers(lines), [("dl-req001", 4)])

    def test_lines_with_newlines_are_accepted(self):
        lines = ["# A\n", "body\n", "# B\n"]
        section = _by_text(lines, "A")[0]
        self.assertEqual((section.start, section.end), (0, 2))

    def test_hash_without_space_is_not_a_heading(self):
        self.assertEqual(ms.sections(["#tag", "####### seven"]), [])


class OutermostTest(unittest.TestCase):
    def test_nested_section_is_dropped(self):
        lines = ["# A", "## A", "# A"]
        kept = ms.outermost(_by_text(lines, "A"))
        self.assertEqual([(s.start, s.end) for s in kept], [(0, 2), (2, 3)])


class LeavesTest(unittest.TestCase):
    def test_only_sections_without_child_headings(self):
        kept = ms.leaves(ms.sections(DOC))
        self.assertEqual(
            [s.identifier for s in kept], ["dl-sub001", "dl-fnc002", "dl-nfr000"]
        )


class IdentifierTest(unittest.TestCase):
    def test_trailing_identifier_in_both_forms(self):
        for text, expected in (
            ("FNC-001: Foo dl-fnc001", "dl-fnc001"),
            ("概要 DLID-fw22p0f4sy1n", "DLID-fw22p0f4sy1n"),
            ("X [MANDATORY] dl-fnc002", "dl-fnc002"),
        ):
            with self.subTest(text=text):
                self.assertEqual(ms.heading_identifier(text), expected)

    def test_comment_form_identifier_with_and_without_space(self):
        """識別子だけを持つ HTML コメントの形（直後に空白なしで付く形を含む）も読む。"""
        for text, expected in (
            ("概要<!-- dl-fnc001 -->", "dl-fnc001"),
            ("概要 <!-- dl-fnc001 -->", "dl-fnc001"),
            ("X [MANDATORY]<!-- DLID-fw22p0f4sy1n -->", "DLID-fw22p0f4sy1n"),
            ("概要<!--dl-fnc001-->", "dl-fnc001"),
        ):
            with self.subTest(text=text):
                self.assertEqual(ms.heading_identifier(text), expected)

    def test_comment_that_is_not_an_identifier_is_not_one(self):
        for text in (
            "概要<!-- メモ -->",
            "概要<!-- dl-short -->",
            "概要<!-- dl-fnc001 --> 本文",
            "<!-- dl-fnc001 --> 概要",
        ):
            with self.subTest(text=text):
                self.assertIsNone(ms.heading_identifier(text))

    def test_no_identifier(self):
        for text in (
            "概要",
            "dl-short",
            "DLID-tooshort",
            "dl-ABCDEF",
            "dl-fnc001 本文",
            "",
        ):
            with self.subTest(text=text):
                self.assertIsNone(ms.heading_identifier(text))

    def test_strip_identifier(self):
        self.assertEqual(ms.strip_identifier("X [CRITICAL] dl-fnc002"), "X [CRITICAL]")
        self.assertEqual(ms.strip_identifier("概要"), "概要")

    def test_strip_comment_form_identifier(self):
        for text, expected in (
            ("概要<!-- dl-fnc001 -->", "概要"),
            ("X [CRITICAL] <!-- DLID-fw22p0f4sy1n -->", "X [CRITICAL]"),
            ("概要<!-- メモ -->", "概要<!-- メモ -->"),
        ):
            with self.subTest(text=text):
                self.assertEqual(ms.strip_identifier(text), expected)

    def test_section_identifier_in_comment_form(self):
        found = ms.sections(
            ["## 概要<!-- dl-fnc001 -->", "本文", "## 別<!-- dl-fnc002 -->"]
        )
        self.assertEqual([s.identifier for s in found], ["dl-fnc001", "dl-fnc002"])
        self.assertEqual([ms.strip_identifier(s.text) for s in found], ["概要", "別"])

    def test_section_identifier(self):
        self.assertEqual(
            _by_text(DOC, "非機能要件 dl-nfr000")[0].identifier, "dl-nfr000"
        )


class DirectIdentifiersTest(unittest.TestCase):
    LINES = [
        "---",
        "doc_link_id: dl-front0",
        "---",
        "# 文書 dl-doc000",
        "## 節 dl-sec000",
        "dl-aaaaaa を実現する。[表示][dl-lnk000] と [dl-lnk001][] は数えない",
        "```",
        "dl-code00",
        "```",
        '[dl-lnk000]: x.md "0000 dl-def000"',
        "| 表 | DLID-aaaaaaaaaaaa |",
    ]

    def test_counts_only_direct_writes(self):
        self.assertEqual(
            ms.direct_identifiers(self.LINES),
            [("dl-aaaaaa", 5), ("DLID-aaaaaaaaaaaa", 10)],
        )

    def test_range(self):
        self.assertEqual(
            ms.direct_identifiers(self.LINES, 6, 11), [("DLID-aaaaaaaaaaaa", 10)]
        )
        # 範囲が コードブロックの中から始まっても、開閉を先頭から追う
        self.assertEqual(ms.direct_identifiers(self.LINES, 7, 9), [])

    def test_frontmatter_end(self):
        self.assertEqual(ms.frontmatter_end(self.LINES), 3)
        self.assertEqual(ms.frontmatter_end(["# x"]), 0)


if __name__ == "__main__":
    unittest.main()
