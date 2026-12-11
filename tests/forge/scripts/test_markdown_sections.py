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


if __name__ == "__main__":
    unittest.main()
