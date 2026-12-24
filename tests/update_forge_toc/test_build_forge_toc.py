#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_forge_toc.py の、索引（.doc-link/toc/<キー>.json）の読み取りのテスト。

doc-link 0.2.13 の配置を読む。ToC の一覧は `toc/<キー>.json`（文書 ID の文字列の配列）、
ToC の内容は `toc/documents/<文書 ID>.json`、文書のパスは DLID 索引の
`documents/<文書 ID>.json` にある。3 つから、同じ文書情報を組み立てられることを確かめる。

実行:
    python3 -m unittest tests.update_forge_toc.test_build_forge_toc -v
"""

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

from tests import REPO_ROOT

BUILD_SCRIPT = (
    REPO_ROOT
    / ".claude"
    / "skills"
    / "update-forge-toc"
    / "scripts"
    / "build_forge_toc.py"
)

DOC_ID = "DLID-aaaaaaaaaaaa"
DOC_PATH = "plugins/forge/docs/sample.md"


def load_build_module():
    spec = importlib.util.spec_from_file_location("build_forge_toc", BUILD_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestLoadEntries(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build = load_build_module()

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        source = self.root / DOC_PATH
        source.parent.mkdir(parents=True)
        source.write_text("# sample\n", encoding="utf-8")
        self.store = self.root / ".doc-link"
        (self.store / "documents").mkdir(parents=True)
        (self.store / "toc" / "documents").mkdir(parents=True)
        self.info = {
            "doc_link_id": DOC_ID,
            "title": "sample",
            "purpose": "purpose",
            "summary": ["a"],
            "tasks": ["b"],
            "keywords": ["c"],
        }
        self._write_state({"doc_link_id": DOC_ID, "path": DOC_PATH})
        (self.store / "toc" / "documents" / f"{DOC_ID}.json").write_text(
            json.dumps(self.info), encoding="utf-8"
        )

    def _write_state(self, state):
        (self.store / "documents" / f"{DOC_ID}.json").write_text(
            json.dumps(state), encoding="utf-8"
        )

    def _write_toc(self, documents):
        toc = {"toc_key": "forge-rules", "documents": documents}
        path = self.store / "toc" / "forge-rules.json"
        path.write_text(json.dumps(toc), encoding="utf-8")

    def test_entry_joins_toc_content_and_path(self):
        self._write_toc([DOC_ID])
        self.assertEqual(
            self.build.load_entries(self.root), [{**self.info, "path": DOC_PATH}]
        )

    def test_item_that_is_not_an_id_string_is_a_build_error(self):
        self._write_toc([123])
        with self.assertRaises(self.build.BuildError):
            self.build.load_entries(self.root)

    def test_object_item_is_a_build_error(self):
        # 旧配置の要素の形（オブジェクト）は読まない
        self._write_toc([{"doc_link_id": DOC_ID, "applied_hash": "x"}])
        with self.assertRaises(self.build.BuildError):
            self.build.load_entries(self.root)

    def test_state_without_path_is_a_build_error(self):
        self._write_state({"doc_link_id": DOC_ID})
        self._write_toc([DOC_ID])
        with self.assertRaises(self.build.BuildError):
            self.build.load_entries(self.root)

    def test_missing_toc_content_is_a_build_error(self):
        (self.store / "toc" / "documents" / f"{DOC_ID}.json").unlink()
        self._write_toc([DOC_ID])
        with self.assertRaises(self.build.BuildError):
            self.build.load_entries(self.root)

    def test_toc_content_without_required_field_names_the_document(self):
        # title・purpose が欠けたときは、KeyError ではなく、文書 ID を添えた BuildError にする
        for field in ("title", "purpose"):
            with self.subTest(field=field):
                info = {k: v for k, v in self.info.items() if k != field}
                (self.store / "toc" / "documents" / f"{DOC_ID}.json").write_text(
                    json.dumps(info), encoding="utf-8"
                )
                self._write_toc([DOC_ID])
                with self.assertRaises(self.build.BuildError) as ctx:
                    self.build.load_entries(self.root)
                self.assertIn(field, str(ctx.exception))
                self.assertIn(DOC_ID, str(ctx.exception))

    def test_old_layout_toc_is_a_build_error(self):
        # 旧配置（.doc-link/tocs/）だけがあり、新配置の ToC が無い
        (self.store / "tocs").mkdir()
        (self.store / "tocs" / "forge-rules.json").write_text(
            json.dumps({"documents": [DOC_ID]}), encoding="utf-8"
        )
        with self.assertRaises(self.build.BuildError):
            self.build.load_entries(self.root)

    def test_document_set_mismatch_is_a_build_error(self):
        self._write_toc([])
        with self.assertRaises(self.build.BuildError):
            self.build.load_entries(self.root)


if __name__ == "__main__":
    unittest.main()
