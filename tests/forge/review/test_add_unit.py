#!/usr/bin/env python3
"""add_unit.py の契約テスト（DES-094 §10.3・§10.7）。

- unit_index を 1 から連番で振り、下書きの末尾へ足す。既存の単位は変えない
- 公開済み・下書きが無い・相対パス・実在しないファイル・owned が空・owned と references の重なり・
  不正な roster_id を exit 1 で拒み、拒んだとき下書きが変わらない
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests import REPO_ROOT

SCRIPTS = REPO_ROOT / "plugins" / "forge" / "skills" / "review" / "scripts"
ADD = SCRIPTS / "add_unit.py"
BEGIN = SCRIPTS / "begin_units.py"


def run(script, *args):
    completed = subprocess.run(
        [sys.executable, str(script), *args], capture_output=True, text=True
    )
    payload = json.loads(completed.stdout) if completed.stdout.strip() else None
    return completed.returncode, payload


class AddUnitTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.files = []
        for name in ("a.md", "b.md", "c.md"):
            f = self.root / name
            f.write_text("x", encoding="utf-8")
            self.files.append(str(f))
        _, payload = run(BEGIN, str(self.root))
        self.rid = payload["roster_id"]
        self.dir = self.root / ".temp" / "forge" / "review" / self.rid
        self.draft = self.dir / "roster_draft.json"

    def tearDown(self):
        self._tmp.cleanup()

    def add(self, owned, references=None, rid=None):
        args = [str(self.root), rid if rid is not None else self.rid, "--owned", *owned]
        if references is not None:
            args += ["--references", *references]
        return run(ADD, *args)

    def draft_text(self):
        return self.draft.read_text(encoding="utf-8")

    def assert_rejected(self, result, draft_before):
        code, payload = result
        self.assertEqual(code, 1)
        self.assertIn("errors", payload)
        self.assertEqual(self.draft_text(), draft_before)

    def test_assigns_sequential_unit_index_and_appends(self):
        self.assertEqual(self.add([self.files[0]]), (0, {"unit_index": 1}))
        self.assertEqual(
            self.add([self.files[1]], [self.files[2]]), (0, {"unit_index": 2})
        )
        self.assertEqual(
            json.loads(self.draft_text()),
            {
                "units": [
                    {"unit_index": 1, "owned": [self.files[0]], "references": []},
                    {
                        "unit_index": 2,
                        "owned": [self.files[1]],
                        "references": [self.files[2]],
                    },
                ]
            },
        )

    def test_existing_units_are_unchanged(self):
        self.add([self.files[0]], [self.files[2]])
        first = json.loads(self.draft_text())["units"][0]
        self.add([self.files[1]])
        self.assertEqual(json.loads(self.draft_text())["units"][0], first)

    def test_multiple_owned_paths(self):
        self.assertEqual(self.add(self.files[:2]), (0, {"unit_index": 1}))
        unit = json.loads(self.draft_text())["units"][0]
        self.assertEqual(unit["owned"], self.files[:2])

    def test_paths_are_normalized(self):
        messy = str(self.root / "." / "a.md")
        self.add([messy])
        self.assertEqual(
            json.loads(self.draft_text())["units"][0]["owned"], [self.files[0]]
        )

    def test_rejects_published_roster(self):
        (self.dir / "roster.json").write_text('{"units": []}', encoding="utf-8")
        before = self.draft_text()
        self.assert_rejected(self.add([self.files[0]]), before)

    def test_rejects_missing_draft(self):
        self.draft.unlink()
        code, payload = self.add([self.files[0]])
        self.assertEqual(code, 1)
        self.assertIn("errors", payload)
        self.assertFalse(self.draft.exists())

    def test_rejects_unknown_roster_id(self):
        code, payload = self.add([self.files[0]], rid="nonexistent")
        self.assertEqual(code, 1)
        self.assertIn("errors", payload)

    def test_rejects_relative_path(self):
        before = self.draft_text()
        self.assert_rejected(self.add(["a.md"]), before)

    def test_rejects_relative_reference(self):
        before = self.draft_text()
        self.assert_rejected(self.add([self.files[0]], ["b.md"]), before)

    def test_rejects_nonexistent_owned(self):
        before = self.draft_text()
        self.assert_rejected(self.add([str(self.root / "none.md")]), before)

    def test_rejects_nonexistent_reference(self):
        before = self.draft_text()
        self.assert_rejected(
            self.add([self.files[0]], [str(self.root / "none.md")]), before
        )

    def test_rejects_directory_as_owned(self):
        before = self.draft_text()
        self.assert_rejected(self.add([str(self.root)]), before)

    def test_rejects_empty_owned(self):
        before = self.draft_text()
        self.assert_rejected(self.add([]), before)

    def test_rejects_owned_references_overlap(self):
        before = self.draft_text()
        self.assert_rejected(
            self.add([self.files[0], self.files[1]], [self.files[1]]), before
        )

    def test_rejects_overlap_after_normalization(self):
        before = self.draft_text()
        messy = str(self.root / "sub" / ".." / "b.md")
        (self.root / "sub").mkdir()
        self.assert_rejected(self.add([self.files[1]], [messy]), before)

    def test_rejects_roster_id_with_separator_dot_or_empty(self):
        for bad in ("a/b", "a\\b", ".", "..", "", "../x"):
            with self.subTest(roster_id=bad):
                code, payload = self.add([self.files[0]], rid=bad)
                self.assertEqual(code, 1)
                self.assertIn("errors", payload)

    def test_missing_owned_option_is_argument_error(self):
        code, _ = run(ADD, str(self.root), self.rid)
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
