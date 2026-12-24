#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""embed_agent_norms.py の契約テスト。

- 共通の文書の一覧は review_target_types.md の §2 から読む（script に持たない）
- 写しは、frontmatter と文書検索のための識別子を除いた原本の本文で、内側の fence より長い fence で囲む
- 生成区間のマーカーの間だけを置き換える。マーカーが 1 組でなければ何も書かずにエラー
- 同じ原本からは常に同じ本文になる

実行:
    python3 -m unittest tests.update_agent_norms.test_embed_agent_norms -v
"""

import importlib.util
import tempfile
import unittest
from pathlib import Path

from tests import REPO_ROOT

SCRIPT = (
    REPO_ROOT
    / ".claude"
    / "skills"
    / "update-agent-norms"
    / "scripts"
    / "embed_agent_norms.py"
)


def load_module():
    spec = importlib.util.spec_from_file_location("embed_agent_norms", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestRenderDocument(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.embed = load_module()

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.docs = Path(self._tmp.name) / "plugins" / "forge" / "docs"
        self.docs.mkdir(parents=True)
        self._root = self.embed.PLUGIN_ROOT
        self.embed.PLUGIN_ROOT = Path(self._tmp.name) / "plugins" / "forge"
        self.addCleanup(setattr, self.embed, "PLUGIN_ROOT", self._root)

    def write(self, name, text):
        path = self.docs / name
        path.write_text(text, encoding="utf-8")
        return path

    def test_strips_frontmatter_and_identifiers(self):
        path = self.write(
            "a.md",
            "---\ndoc_link_id: DLID-aaaa\n---\n\n# 題 DLID-bbbb\n\n## 節 DLID-cccc\n\n"
            '[x]: ./y.md "0123 DLID-dddd"\n',
        )
        out = self.embed.render_document(path)
        self.assertNotIn("DLID", out)
        self.assertNotIn("doc_link_id", out)
        self.assertTrue(out.startswith("### 題\n"))
        self.assertIn("原本: `${CLAUDE_PLUGIN_ROOT}/docs/a.md`", out)
        self.assertIn("## 節", out)

    def test_strips_short_form_identifiers_and_keeps_labels(self):
        path = self.write(
            "a.md",
            "# 題 dl-aaaaaa\n\n## 節 [MANDATORY] dl-bbbbbb\n\n[節][dl-bbbbbb] を読む。\n\n"
            '[dl-bbbbbb]: ./y.md#節-dl-bbbbbb "0123 dl-bbbbbb"\n',
        )
        out = self.embed.render_document(path)
        self.assertIn("## 節 [MANDATORY]\n", out)
        self.assertIn("[節][dl-bbbbbb] を読む。", out)
        self.assertIn('[dl-bbbbbb]: ./y.md#節-dl-bbbbbb "0123"', out)
        self.assertNotIn("dl-aaaaaa", out)

    def test_strips_comment_form_identifiers(self):
        """識別子だけを持つ HTML コメントの形（直後に空白なしで付く形を含む）も、写しに持ち込まない。"""
        path = self.write(
            "a.md",
            "# 題<!-- dl-aaaaaa -->\n\n## 節 [MANDATORY] <!-- DLID-bbbbbbbbbbbb -->\n\n"
            "本文<!-- メモ -->\n",
        )
        out = self.embed.render_document(path)
        self.assertIn("## 節 [MANDATORY]\n", out)
        self.assertTrue(out.startswith("### 題\n"))
        self.assertNotIn("dl-aaaaaa", out)
        self.assertNotIn("bbbbbbbbbbbb", out)
        self.assertIn("本文<!-- メモ -->", out)

    def test_fence_is_longer_than_inner_fences(self):
        path = self.write(
            "b.md", "# t\n\n```mermaid\nA-->B\n```\n\n````text\nx\n````\n"
        )
        out = self.embed.render_document(path)
        self.assertIn("`````text\n", out)
        self.assertTrue(out.endswith("\n`````"))

    def test_document_without_title_is_an_error(self):
        path = self.write("c.md", "本文だけ\n")
        with self.assertRaises(self.embed.EmbedError):
            self.embed.render_document(path)

    def test_same_source_gives_same_output(self):
        path = self.write("d.md", "# t\n\n本文\n")
        self.assertEqual(
            self.embed.render_document(path), self.embed.render_document(path)
        )


class TestEmbed(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.embed = load_module()

    def test_replaces_only_between_markers(self):
        e = self.embed
        text = f"前\n{e.BEGIN}\n古い\n{e.END}\n後\n"
        out = e.embed(text, f"{e.BEGIN}\n新しい\n{e.END}", "x.md")
        self.assertEqual(out, f"前\n{e.BEGIN}\n新しい\n{e.END}\n後\n")
        self.assertEqual(e.embed(out, f"{e.BEGIN}\n新しい\n{e.END}", "x.md"), out)

    def test_block_text_is_not_interpreted_as_a_replacement_pattern(self):
        e = self.embed
        block = f"{e.BEGIN}\n\\1 \\g<0> \\n\n{e.END}"
        out = e.embed(f"{e.BEGIN}\n{e.END}\n", block, "x.md")
        self.assertIn("\\1 \\g<0> \\n", out)

    def test_missing_or_duplicated_markers_are_errors(self):
        e = self.embed
        for text in (
            "マーカー無し\n",
            f"{e.BEGIN}\n",
            f"{e.BEGIN}\n{e.END}\n{e.BEGIN}\n{e.END}\n",
        ):
            with self.assertRaises(e.EmbedError, msg=text):
                e.embed(text, "x", "x.md")

    def test_markers_in_wrong_order_are_an_error(self):
        e = self.embed
        with self.assertRaises(e.EmbedError):
            e.embed(f"{e.END}\n{e.BEGIN}\n", "x", "x.md")


class TestCommonDocuments(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.embed = load_module()

    def test_common_documents_come_from_review_target_types(self):
        names = [p.name for p in self.embed.common_documents()]
        self.assertEqual(
            names,
            [
                "review_criteria_generic.md",
                "review_priorities_spec.md",
                "scope_proportionality_spec.md",
                "error_classification_spec.md",
            ],
        )

    def test_build_fails_without_writing_when_an_agent_has_no_markers(self):
        e = self.embed
        with tempfile.TemporaryDirectory() as tmp:
            agents = Path(tmp)
            (agents / "reviewer.md").write_text(
                f"{e.BEGIN}\n{e.END}\n", encoding="utf-8"
            )
            (agents / "evaluator.md").write_text("マーカー無し\n", encoding="utf-8")
            with self.assertRaises(e.EmbedError):
                e.build(agents)
            self.assertEqual(
                (agents / "reviewer.md").read_text(encoding="utf-8"),
                f"{e.BEGIN}\n{e.END}\n",
            )


if __name__ == "__main__":
    unittest.main()
