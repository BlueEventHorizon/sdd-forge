#!/usr/bin/env python3
"""apply_link_titles.py（title の無いリンクの定義へ title を書く CLI）のテスト。"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests import REPO_ROOT

SCRIPT = (
    REPO_ROOT
    / "plugins"
    / "forge"
    / "skills"
    / "update-db-links"
    / "scripts"
    / "apply_link_titles.py"
)

DOC = """# A dl-a00001

本文は [B][b] と [C][c] を参照する。

[b]: b.md
[c]: c.md#old-anchor
[d]: d.md "0000 dl-d00001"
"""


def _finding(line, target, **extra):
    finding = {
        "category": "link_without_dlid",
        "kind": "definition",
        "source_path": "docs/a.md",
        "line": line,
        "target": target,
        "suggested_title": "abc123 dl-b00001",
    }
    finding.update(extra)
    return finding


class ApplyLinkTitlesTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name).resolve()
        self.doc = self.root / "docs" / "a.md"
        self.doc.parent.mkdir(parents=True)
        self.doc.write_text(DOC, encoding="utf-8")
        self.place = self.root / ".temp" / "doc-link" / "check-links"
        self.place.mkdir(parents=True)

    def run_cli(self, findings, detail_name="detail-specs.json"):
        detail = self.place / detail_name
        detail.write_text(json.dumps({"findings": findings}), encoding="utf-8")
        return self.run_detail(detail)

    def run_detail(self, detail):
        proc = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--project-root",
                str(self.root),
                "--detail",
                str(detail),
            ],
            capture_output=True,
            text=True,
        )
        return proc.returncode, json.loads(proc.stdout) if proc.stdout else None

    def lines(self):
        return self.doc.read_text(encoding="utf-8").split("\n")

    def test_keeps_crlf(self):
        self.doc.write_bytes(DOC.replace("\n", "\r\n").encode())
        code, out = self.run_cli([_finding(5, "b.md")])
        self.assertEqual(code, 0)
        self.assertEqual(out["skipped"], [])
        expected = DOC.replace("[b]: b.md\n", '[b]: b.md "abc123 dl-b00001"\n')
        self.assertEqual(self.doc.read_bytes(), expected.replace("\n", "\r\n").encode())

    def test_writes_title_to_definition_without_title(self):
        code, out = self.run_cli([_finding(5, "b.md")])
        self.assertEqual(code, 0)
        self.assertEqual(self.lines()[4], '[b]: b.md "abc123 dl-b00001"')
        self.assertEqual(out["written"][0]["anchor_fixed"], False)
        self.assertEqual(out["skipped"], [])

    def test_decoded_target_matches_without_changing_the_encoded_path(self):
        self.doc.write_text("[b]: ./Design%20Notes.md#old%20anchor\n", encoding="utf-8")
        code, out = self.run_cli(
            [
                _finding(
                    1,
                    "./Design Notes.md#old anchor",
                    resolved_path="docs/Design Notes.md",
                    current_anchor="new-anchor",
                )
            ]
        )
        self.assertEqual(code, 0)
        self.assertEqual(out["skipped"], [])
        self.assertEqual(
            self.lines()[0], '[b]: ./Design%20Notes.md#new-anchor "abc123 dl-b00001"'
        )

    def test_does_not_confuse_encoded_hash_in_path_with_fragment_separator(self):
        self.doc.write_text("[b]: a.md#b\n", encoding="utf-8")
        code, out = self.run_cli([_finding(1, "a.md#b", resolved_path="docs/a.md#b")])
        self.assertEqual(code, 0)
        self.assertEqual(len(out["skipped"]), 1)
        self.assertEqual(self.lines()[0], "[b]: a.md#b")

    def test_writes_title_to_link_within_the_same_document(self):
        self.doc.write_text("[b]: #見出し-dl-b00001\n", encoding="utf-8")
        resolved = self.doc.relative_to(self.root).as_posix()
        code, out = self.run_cli(
            [_finding(1, "#見出し-dl-b00001", resolved_path=resolved)]
        )
        self.assertEqual(code, 0)
        self.assertEqual(out["skipped"], [])
        self.assertEqual(self.lines()[0], '[b]: #見出し-dl-b00001 "abc123 dl-b00001"')

    def test_fixes_anchor_together_with_title(self):
        code, out = self.run_cli(
            [_finding(6, "c.md#old-anchor", current_anchor="new-anchor-dl-c00001")]
        )
        self.assertEqual(code, 0)
        self.assertEqual(
            self.lines()[5], '[c]: c.md#new-anchor-dl-c00001 "abc123 dl-b00001"'
        )
        self.assertTrue(out["written"][0]["anchor_fixed"])

    def test_does_not_rewrite_existing_title(self):
        code, out = self.run_cli([_finding(7, "d.md")])
        self.assertEqual(code, 0)
        self.assertEqual(self.lines()[6], '[d]: d.md "0000 dl-d00001"')
        self.assertIn("既に title", out["skipped"][0]["reason"])

    def test_skips_findings_that_need_judgment(self):
        before = self.doc.read_text(encoding="utf-8")
        code, out = self.run_cli(
            [
                _finding(5, "b.md", kind="inline"),
                _finding(
                    5,
                    "b.md",
                    suggested_title=None,
                    suggested_title_unavailable_reason="fragment_unresolved",
                ),
                _finding(3, "b.md"),
                _finding(5, "other.md"),
                {"category": "path_mismatch", "source_path": "docs/a.md", "line": 5},
                {"category": "absent", "source_path": "docs/a.md", "line": 6},
            ]
        )
        self.assertEqual(code, 0)
        self.assertEqual(out["written"], [])
        self.assertEqual(len(out["skipped"]), 4)
        self.assertEqual(out["other_findings"], {"absent": 1, "path_mismatch": 1})
        self.assertEqual(self.doc.read_text(encoding="utf-8"), before)

    def test_preserves_other_lines_and_trailing_newline(self):
        self.run_cli([_finding(5, "b.md")])
        text = self.doc.read_text(encoding="utf-8")
        self.assertTrue(text.endswith("\n"))
        self.assertEqual(text.replace(' "abc123 dl-b00001"', ""), DOC)

    def test_detail_outside_place_is_rejected(self):
        detail = self.root / "detail.json"
        detail.write_text(json.dumps({"findings": []}), encoding="utf-8")
        code, out = self.run_detail(detail)
        self.assertEqual(code, 1)
        self.assertTrue(out["errors"])

    def test_malformed_detail_is_rejected(self):
        detail = self.place / "detail-specs.json"
        detail.write_text("{", encoding="utf-8")
        code, out = self.run_detail(detail)
        self.assertEqual(code, 1)
        self.assertTrue(out["errors"])

    def test_source_outside_project_is_skipped(self):
        code, out = self.run_cli([_finding(5, "b.md", source_path="../x.md")])
        self.assertEqual(code, 0)
        self.assertIn("外", out["skipped"][0]["reason"])

    def test_identifier_label_with_other_suggested_identifier_is_skipped(self):
        # ラベルは節の識別子なのに、フラグメントが無く文書の識別子が示された（節を指していない）
        self.doc.write_text(DOC + "[dl-s00001]: e.md\n", encoding="utf-8")
        code, out = self.run_cli([_finding(8, "e.md", suggested_title="abc dl-e00001")])
        self.assertEqual(code, 0)
        self.assertEqual(self.lines()[7], "[dl-s00001]: e.md")
        self.assertEqual(out["written"], [])
        self.assertIn("dl-s00001", out["skipped"][0]["reason"])

    def test_identifier_label_matching_suggested_identifier_is_written(self):
        self.doc.write_text(DOC + "[dl-s00001]: e.md#x-dl-s00001\n", encoding="utf-8")
        code, out = self.run_cli(
            [_finding(8, "e.md#x-dl-s00001", suggested_title="abc dl-s00001")]
        )
        self.assertEqual(code, 0)
        self.assertEqual(
            self.lines()[7], '[dl-s00001]: e.md#x-dl-s00001 "abc dl-s00001"'
        )
        self.assertEqual(out["skipped"], [])

    def test_missing_argument_exit_2(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT)], capture_output=True, text=True
        )
        self.assertEqual(proc.returncode, 2)


class FragmentAndDisplayTest(unittest.TestCase):
    """アンカーの不一致の修正と、表示名の節番号の書き直し。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name).resolve()
        self.place = self.root / ".temp" / "doc-link" / "check-links"
        self.place.mkdir(parents=True)
        (self.root / "docs" / "req").mkdir(parents=True)
        (self.root / "docs" / "design").mkdir(parents=True)
        self.target = self.root / "docs" / "req" / "REQ-001.md"
        self.target.write_text(
            "# REQ-001 要件 dl-doc001\n\n## 3.2 計画書を作る dl-sec001\n\n本文\n\n## 計画を直す dl-sec002\n",
            encoding="utf-8",
        )
        self.source = self.root / "docs" / "design" / "DES-001.md"

    def write_source(self, text):
        self.source.write_text(text, encoding="utf-8")

    def run_cli(self, findings):
        detail = self.place / "detail-specs.json"
        detail.write_text(json.dumps({"findings": findings}), encoding="utf-8")
        proc = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--project-root",
                str(self.root),
                "--detail",
                str(detail),
            ],
            capture_output=True,
            text=True,
        )
        return proc.returncode, json.loads(proc.stdout)

    def mismatch(self, line, target, anchor, dlid="dl-sec001"):
        return {
            "category": "fragment_mismatch",
            "source_path": "docs/design/DES-001.md",
            "line": line,
            "target": target,
            "current_anchor": anchor,
            "dlid": dlid,
            "resolved_path": "docs/req/REQ-001.md",
        }

    def test_fragment_mismatch_with_title_is_fixed(self):
        self.write_source(
            '本文 [REQ-001 §3.2][dl-sec001]\n\n[dl-sec001]: ../req/REQ-001.md#old "h dl-sec001"\n'
        )
        code, out = self.run_cli(
            [self.mismatch(3, "../req/REQ-001.md#old", "32-計画書を作る-dl-sec001")]
        )
        self.assertEqual(code, 0)
        self.assertEqual(out["anchors_fixed"][0]["anchor"], "32-計画書を作る-dl-sec001")
        self.assertIn(
            '[dl-sec001]: ../req/REQ-001.md#32-計画書を作る-dl-sec001 "h dl-sec001"',
            self.source.read_text(encoding="utf-8"),
        )

    def test_fragment_mismatch_without_title_is_skipped(self):
        self.write_source("[dl-sec001]: ../req/REQ-001.md#old\n")
        code, out = self.run_cli([self.mismatch(1, "../req/REQ-001.md#old", "x")])
        self.assertEqual(code, 0)
        self.assertEqual(out["anchors_fixed"], [])
        self.assertIn("title が無い", out["skipped"][0]["reason"])

    def test_fragment_mismatch_keeps_encoded_path_and_existing_title(self):
        self.write_source('[dl-sec001]: ../req/Design%20Notes.md#old "h dl-sec001"\n')
        finding = self.mismatch(1, "../req/Design Notes.md#old", "new")
        finding["resolved_path"] = "docs/req/Design Notes.md"
        code, out = self.run_cli([finding])
        self.assertEqual(code, 0)
        self.assertEqual(out["skipped"], [])
        self.assertEqual(
            self.source.read_text(encoding="utf-8"),
            '[dl-sec001]: ../req/Design%20Notes.md#new "h dl-sec001"\n',
        )

    def test_display_number_follows_the_fixed_anchor(self):
        """アンカーを直したリンクの表示名の番号を、指し先の見出しの今の番号へ直す"""
        self.write_source(
            "前は [REQ-001 §2.9][dl-sec001] だった。同じ行に [REQ-001 §3.2][dl-sec001] もある。\n\n"
            "```markdown\n[REQ-001 §1.1][dl-sec001]\n```\n\n"
            '[dl-sec001]: ../req/REQ-001.md#29-計画書を作る-dl-sec001 "h dl-sec001"\n'
        )
        code, out = self.run_cli(
            [
                self.mismatch(
                    7,
                    "../req/REQ-001.md#29-計画書を作る-dl-sec001",
                    "32-計画書を作る-dl-sec001",
                )
            ]
        )
        self.assertEqual(code, 0)
        text = self.source.read_text(encoding="utf-8")
        self.assertIn(
            "前は [REQ-001 §3.2][dl-sec001] だった。同じ行に [REQ-001 §3.2][dl-sec001] もある。",
            text,
        )
        self.assertIn(
            "[REQ-001 §1.1][dl-sec001]", text
        )  # コードブロックの中は書き直さない
        self.assertEqual(
            [(u["from"], u["to"]) for u in out["display_numbers_updated"]],
            [("2.9", "3.2")],
        )

    def test_display_number_is_kept_when_heading_has_no_number(self):
        self.write_source(
            '[REQ-001 §4.1][dl-sec002]\n\n[dl-sec002]: ../req/REQ-001.md#old "h dl-sec002"\n'
        )
        code, out = self.run_cli(
            [
                self.mismatch(
                    3, "../req/REQ-001.md#old", "計画を直す-dl-sec002", dlid="dl-sec002"
                )
            ]
        )
        self.assertEqual(code, 0)
        self.assertEqual(out["display_numbers_updated"], [])
        self.assertIn(
            "[REQ-001 §4.1][dl-sec002]", self.source.read_text(encoding="utf-8")
        )

    def test_labels_that_are_not_identifiers_are_ignored(self):
        self.write_source(
            '[REQ-001 §2.9][req-001]\n\n[req-001]: ../req/REQ-001.md#old "h dl-sec001"\n'
        )
        code, out = self.run_cli(
            [self.mismatch(3, "../req/REQ-001.md#old", "32-計画書を作る-dl-sec001")]
        )
        self.assertEqual(code, 0)
        self.assertEqual(len(out["anchors_fixed"]), 1)
        self.assertEqual(out["display_numbers_updated"], [])
        self.assertIn(
            "[REQ-001 §2.9][req-001]", self.source.read_text(encoding="utf-8")
        )

    def test_display_is_not_touched_without_findings(self):
        """検出事項が無ければ、どの文書も読み書きしない（全文書を走査しない）"""
        self.write_source(
            '[REQ-001 §2.9][dl-sec001]\n\n[dl-sec001]: ../req/REQ-001.md#a "h dl-sec001"\n'
        )
        code, out = self.run_cli([])
        self.assertEqual(code, 0)
        self.assertEqual(out["display_numbers_updated"], [])
        self.assertIn(
            "[REQ-001 §2.9][dl-sec001]", self.source.read_text(encoding="utf-8")
        )


if __name__ == "__main__":
    unittest.main()
