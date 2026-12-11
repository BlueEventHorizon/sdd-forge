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

    def test_writes_title_to_definition_without_title(self):
        code, out = self.run_cli([_finding(5, "b.md")])
        self.assertEqual(code, 0)
        self.assertEqual(self.lines()[4], '[b]: b.md "abc123 dl-b00001"')
        self.assertEqual(out["written"][0]["anchor_fixed"], False)
        self.assertEqual(out["skipped"], [])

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

    def test_missing_argument_exit_2(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT)], capture_output=True, text=True
        )
        self.assertEqual(proc.returncode, 2)


if __name__ == "__main__":
    unittest.main()
