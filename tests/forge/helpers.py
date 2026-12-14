#!/usr/bin/env python3
"""
forge テスト共通ヘルパー

ファイルシステムを使うテストの基底クラスを提供する。
"""

import shutil
import tempfile
import unittest
from pathlib import Path


CATALOG_HEADING = "重大度カタログ"


def write_severity_catalog(directory):
    """評価の ``--basis`` が指す、重大度カタログの文書を書き、``--basis`` の値を返す。

    節の見出しには DLID を付ける（照合で外されることを含めて確かめるため）。節の表は 3 つの
    severity を 1 行ずつ持ち、同位の見出しの先に別の severity の行を置かない。
    """
    path = Path(directory) / "catalog.md"
    path.write_text(
        "# 規範\n\n"
        f"## {CATALOG_HEADING} DLID-abc123def456\n\n"
        "| 違反 | severity |\n| --- | --- |\n"
        "| 重い違反 | 🔴 critical |\n"
        "| 中の違反 | 🟡 major |\n"
        "| 軽い違反 | 🟢 minor |\n",
        encoding="utf-8",
    )
    return f"{path}#{CATALOG_HEADING}"


class _FsTestCase(unittest.TestCase):
    """ファイルシステムを使うテストの基底クラス"""

    def setUp(self):
        self.tmpdir = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _write_file(self, rel_path, content=""):
        """テスト用ファイルを作成する。"""
        p = self.tmpdir / rel_path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return p
