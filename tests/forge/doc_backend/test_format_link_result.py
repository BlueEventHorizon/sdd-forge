#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""format_link_result.py のユニットテスト。

検証項目:

- 実在する文書を、渡された順のまま、文書 ID とセクション ID だけで `Related documents:` 形式にする（パスを載せない）
- 文書ごとの関連の強さ・セクションを、返された値のまま運ぶ。関連理由は、連続する空白を 1 つにまとめて運ぶ
- セクションが返らなかった文書（省略・空配列）を、その旨とともに載せる
- 実在しないパスの文書を除き、件数を `excluded_count` と `notices` で返す
- 絶対パスと、プロジェクトルートの外へ出るパスの文書を除く
- 0 件（全件除外を含む）では空のヘッダだけを返す
- 入力の `reason` は省略でき、改行を含んでも 1 行にする
- 入力の形が不正なら、エラーにする
- CLI 契約（終了コード・JSON のみの出力）

実行:
  python3 -m unittest tests.forge.doc_backend.test_format_link_result -v
"""

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from tests import REPO_ROOT

_SCRIPT_PATH = (
    REPO_ROOT
    / "plugins"
    / "forge"
    / "scripts"
    / "doc_backend"
    / "format_link_result.py"
)

_spec = importlib.util.spec_from_file_location(
    "doc_backend_format_link_result", _SCRIPT_PATH
)
format_link_result = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(format_link_result)


def _document(path, relevance="yes", sections=None, doc_link_id="dl-doc001"):
    """検索結果の 1 文書（doc-link が返す形）。"""
    entry = {
        "doc_link_id": doc_link_id,
        "recorded_path": path,
        "relevance": relevance,
        "reason": "関連理由",
    }
    if sections is not None:
        entry["sections"] = sections
    return entry


def _stdin(*documents):
    return json.dumps({"documents": list(documents)}, ensure_ascii=False)


class _Base(unittest.TestCase):
    """tempdir の project root と文書の配置を持つ基盤。"""

    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self.root = Path(self._tmpdir.name).resolve()

    def tearDown(self):
        self._tmpdir.cleanup()

    def put(self, relative_path):
        path = self.root / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# doc\n", encoding="utf-8")

    def run_with(self, *documents):
        loaded = format_link_result.load_documents(_stdin(*documents))
        return format_link_result.run(loaded, self.root)


class RunTest(_Base):
    def test_existing_documents_keep_given_order_without_paths(self):
        self.put("docs/rules/b.md")
        self.put("docs/rules/a.md")
        payload = self.run_with(
            _document("docs/rules/b.md", doc_link_id="dl-bbb222"),
            _document("docs/rules/a.md", doc_link_id="dl-aaa111"),
        )
        self.assertEqual(
            [d["doc_link_id"] for d in payload["documents"]], ["dl-bbb222", "dl-aaa111"]
        )
        self.assertNotIn("docs/rules", json.dumps(payload, ensure_ascii=False))
        self.assertEqual(payload["excluded_count"], 0)
        self.assertEqual(payload["notices"], [])

    def test_sections_relevance_and_reason_are_carried_as_returned(self):
        self.put("docs/specs/a.md")
        self.put("docs/specs/b.md")
        payload = self.run_with(
            _document(
                "docs/specs/a.md",
                relevance="yes",
                doc_link_id="dl-aaa111",
                sections=[
                    {"section_id": "dl-sec002", "heading": "2. 決定"},
                    {"section_id": "dl-sec001", "heading": "1. 概要"},
                ],
            ),
            _document("docs/specs/b.md", relevance="maybe", doc_link_id="dl-bbb222"),
        )
        self.assertEqual(
            payload["result"],
            "Related documents:\n\n"
            "- dl-aaa111 [yes] 関連理由\n"
            "  - dl-sec002 2. 決定\n"
            "  - dl-sec001 1. 概要\n"
            "- dl-bbb222 [maybe] 関連理由\n"
            "  - （セクションの指定なし）\n",
        )
        self.assertEqual(
            payload["documents"],
            [
                {
                    "doc_link_id": "dl-aaa111",
                    "relevance": "yes",
                    "reason": "関連理由",
                    "sections": [
                        {"section_id": "dl-sec002", "heading": "2. 決定"},
                        {"section_id": "dl-sec001", "heading": "1. 概要"},
                    ],
                },
                {
                    "doc_link_id": "dl-bbb222",
                    "relevance": "maybe",
                    "reason": "関連理由",
                    "sections": [],
                },
            ],
        )

    def test_reason_is_optional_and_kept_on_one_line(self):
        self.put("docs/specs/a.md")
        self.put("docs/specs/b.md")
        without = _document("docs/specs/a.md", doc_link_id="dl-aaa111")
        del without["reason"]
        multi = _document("docs/specs/b.md", doc_link_id="dl-bbb222")
        multi["reason"] = "1 行目\n2 行目"
        payload = self.run_with(without, multi)
        self.assertEqual(
            payload["result"],
            "Related documents:\n\n"
            "- dl-aaa111 [yes]\n"
            "  - （セクションの指定なし）\n"
            "- dl-bbb222 [yes] 1 行目 2 行目\n"
            "  - （セクションの指定なし）\n",
        )

    def test_empty_sections_is_same_as_omitted(self):
        self.put("docs/specs/a.md")
        payload = self.run_with(_document("docs/specs/a.md", sections=[]))
        self.assertEqual(payload["documents"][0]["sections"], [])
        self.assertIn("（セクションの指定なし）", payload["result"])

    def test_missing_document_is_excluded_and_counted(self):
        self.put("docs/rules/a.md")
        payload = self.run_with(
            _document("docs/rules/a.md", doc_link_id="dl-aaa111"),
            _document(
                "docs/rules/gone.md",
                doc_link_id="dl-gone01",
                sections=[{"section_id": "dl-sec001", "heading": "1. 概要"}],
            ),
        )
        self.assertNotIn("dl-gone01", payload["result"])
        self.assertNotIn("dl-sec001", payload["result"])
        self.assertEqual(len(payload["documents"]), 1)
        self.assertEqual(payload["excluded_count"], 1)
        self.assertEqual(len(payload["notices"]), 1)
        self.assertIn("1", payload["notices"][0])

    def test_absolute_path_is_excluded(self):
        self.put("docs/rules/a.md")
        payload = self.run_with(_document(str(self.root / "docs/rules/a.md")))
        self.assertEqual(payload["result"], "Related documents:\n")
        self.assertEqual(payload["excluded_count"], 1)

    def test_path_escaping_root_is_excluded(self):
        outside = self.root.parent / "outside_format_link_result.md"
        outside.write_text("# doc\n", encoding="utf-8")
        self.addCleanup(outside.unlink)
        payload = self.run_with(_document(f"../{outside.name}"))
        self.assertEqual(payload["result"], "Related documents:\n")
        self.assertEqual(payload["excluded_count"], 1)

    def test_no_documents_returns_empty_header(self):
        payload = self.run_with()
        self.assertEqual(payload["result"], "Related documents:\n")
        self.assertEqual(payload["documents"], [])
        self.assertEqual(payload["excluded_count"], 0)
        self.assertEqual(payload["notices"], [])


class LoadDocumentsTest(unittest.TestCase):
    def assert_rejected(self, text, fragment):
        with self.assertRaises(format_link_result.InputError) as caught:
            format_link_result.load_documents(text)
        self.assertIn(fragment, str(caught.exception))

    def test_not_json_is_rejected(self):
        self.assert_rejected("docs/specs/a.md", "JSON として読めません")

    def test_missing_documents_is_rejected(self):
        self.assert_rejected("{}", "documents 配列")

    def test_unknown_relevance_is_rejected(self):
        self.assert_rejected(
            _stdin(_document("docs/specs/a.md", relevance="high")), "relevance"
        )

    def test_missing_relevance_is_rejected(self):
        entry = _document("docs/specs/a.md")
        del entry["relevance"]
        self.assert_rejected(_stdin(entry), "relevance")

    def test_missing_path_is_rejected(self):
        entry = _document("docs/specs/a.md")
        del entry["recorded_path"]
        self.assert_rejected(_stdin(entry), "recorded_path")

    def test_missing_doc_link_id_is_rejected(self):
        entry = _document("docs/specs/a.md")
        del entry["doc_link_id"]
        self.assert_rejected(_stdin(entry), "doc_link_id")

    def test_section_without_id_is_rejected(self):
        self.assert_rejected(
            _stdin(_document("docs/specs/a.md", sections=[{"heading": "1. 概要"}])),
            "section_id",
        )

    def test_section_without_heading_is_rejected(self):
        self.assert_rejected(
            _stdin(
                _document("docs/specs/a.md", sections=[{"section_id": "dl-sec001"}])
            ),
            "heading",
        )

    def test_reason_not_text_is_rejected(self):
        entry = _document("docs/specs/a.md")
        entry["reason"] = ["x"]
        self.assert_rejected(_stdin(entry), "reason")

    def test_sections_not_list_is_rejected(self):
        self.assert_rejected(
            _stdin(_document("docs/specs/a.md", sections="dl-sec001")), "sections"
        )


class CliContractTest(_Base):
    def _run_cli(self, stdin_text, *args):
        return subprocess.run(
            [sys.executable, str(_SCRIPT_PATH), *args],
            input=stdin_text,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )

    def test_cli_outputs_json_only(self):
        self.put("docs/specs/a.md")
        completed = self._run_cli(
            _stdin(
                _document(
                    "docs/specs/a.md",
                    doc_link_id="dl-aaa111",
                    sections=[{"section_id": "dl-sec001", "heading": "1. 概要"}],
                ),
                _document("docs/specs/gone.md"),
            ),
            "--project-root",
            str(self.root),
        )
        self.assertEqual(completed.returncode, 0)
        payload = json.loads(completed.stdout)
        self.assertEqual(
            payload["result"],
            "Related documents:\n\n- dl-aaa111 [yes] 関連理由\n  - dl-sec001 1. 概要\n",
        )
        self.assertEqual(payload["excluded_count"], 1)
        self.assertEqual(completed.stderr, "")

    def test_cli_without_documents_succeeds(self):
        completed = self._run_cli(_stdin(), "--project-root", str(self.root))
        self.assertEqual(completed.returncode, 0)
        payload = json.loads(completed.stdout)
        self.assertEqual(payload["result"], "Related documents:\n")

    def test_cli_invalid_input_exits_1_with_errors(self):
        completed = self._run_cli("not json", "--project-root", str(self.root))
        self.assertEqual(completed.returncode, 1)
        payload = json.loads(completed.stdout)
        self.assertEqual(list(payload.keys()), ["errors"])
        self.assertEqual(completed.stderr, "")

    def test_cli_rejects_positional_paths(self):
        completed = self._run_cli(
            _stdin(), "--project-root", str(self.root), "docs/specs/a.md"
        )
        self.assertEqual(completed.returncode, 2)
        self.assertEqual(completed.stdout, "")


if __name__ == "__main__":
    unittest.main()
