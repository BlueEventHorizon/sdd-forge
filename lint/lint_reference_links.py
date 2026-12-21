#!/usr/bin/env python3
"""lint: Markdown 文書のリファレンスリンクの定義が壊れていないことを検査する。

- 1 行に定義（`[ラベル]: 宛先`）が 2 つ以上無い（定義の行の間の改行が消えた状態）
- 本文の `[表示名][ラベル]` に、同じ文書の中の定義がある

どちらの状態でも、参照はリンクにならず、そのままの文字で表示される。フォーマッタは
この状態を正しい本文として扱うので、`dprint check` では検出されない。

実行:
    python3 -m unittest lint.lint_reference_links -v
"""

import unittest
from pathlib import Path

from lint import REPO_ROOT
from lint.adr_rules import undefined_reference_labels
from lint.reference_link_rules import joined_definitions

#: 検査する Markdown 文書（リポジトリのルートからの glob）。
TARGET_GLOBS = ("*.md", "docs/**/*.md", "plugins/**/*.md", ".claude/skills/**/*.md")


def markdown_files() -> list[Path]:
    return sorted({path for glob in TARGET_GLOBS for path in REPO_ROOT.glob(glob)})


class TestReferenceLinkDefinitions(unittest.TestCase):
    def test_targets_exist(self):
        self.assertTrue(
            markdown_files(), "検査する Markdown 文書が 1 件も無い（glob の誤りの疑い）"
        )

    def test_no_joined_definitions(self):
        found = [
            f"{path.relative_to(REPO_ROOT)}:{lineno}: {line}"
            for path in markdown_files()
            for lineno, line in joined_definitions(path)
        ]
        self.assertEqual(
            found,
            [],
            "1 行に定義が 2 つ以上ある（定義ごとに行を分ける）:\n" + "\n".join(found),
        )

    def test_every_reference_has_a_definition(self):
        found = [
            f"{path.relative_to(REPO_ROOT)}:{lineno}: [{label}]"
            for path in markdown_files()
            for lineno, label in undefined_reference_labels(path)
        ]
        self.assertEqual(
            found,
            [],
            "本文で使っているラベルの定義が無い:\n" + "\n".join(found),
        )


if __name__ == "__main__":
    unittest.main()
