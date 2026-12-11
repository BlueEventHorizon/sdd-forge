#!/usr/bin/env python3
"""begin_units.py の契約テスト（DES-094 §10.3・§10.7）。

- roster_id を採番して標準出力へ返し、単位が 0 個の下書きを作る
- 呼ぶたびに別の roster_id になる
- 置き場を作れないとき、作りかけを残さず exit 1 になる
"""

import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests import REPO_ROOT

SCRIPT = (
    REPO_ROOT / "plugins" / "forge" / "skills" / "review" / "scripts" / "begin_units.py"
)


def run(*args):
    completed = subprocess.run(
        [sys.executable, str(SCRIPT), *args], capture_output=True, text=True
    )
    payload = json.loads(completed.stdout) if completed.stdout.strip() else None
    return completed.returncode, payload


class BeginUnitsTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.base = self.root / ".temp" / "forge" / "review"

    def tearDown(self):
        self._tmp.cleanup()

    def test_returns_roster_id_and_creates_empty_draft(self):
        code, payload = run(str(self.root))
        self.assertEqual(code, 0)
        self.assertEqual(list(payload), ["roster_id"])
        draft = self.base / payload["roster_id"] / "roster_draft.json"
        self.assertEqual(json.loads(draft.read_text(encoding="utf-8")), {"units": []})
        self.assertFalse((self.base / payload["roster_id"] / "roster.json").exists())

    def test_each_call_gets_a_new_roster_id(self):
        _, first = run(str(self.root))
        _, second = run(str(self.root))
        self.assertNotEqual(first["roster_id"], second["roster_id"])

    def test_roster_id_is_a_single_directory_name(self):
        _, payload = run(str(self.root))
        rid = payload["roster_id"]
        self.assertTrue(rid)
        self.assertNotIn("/", rid)
        self.assertNotIn(rid, (".", ".."))

    def test_project_root_not_a_directory_fails(self):
        code, payload = run(str(self.root / "missing"))
        self.assertEqual(code, 1)
        self.assertIn("errors", payload)
        self.assertFalse((self.root / "missing").exists())

    def test_uncreatable_location_fails_without_leftovers(self):
        # .temp がファイルのため、置き場を作れない
        (self.root / ".temp").write_text("", encoding="utf-8")
        code, payload = run(str(self.root))
        self.assertEqual(code, 1)
        self.assertIn("errors", payload)
        self.assertTrue((self.root / ".temp").is_file())
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), [".temp"])

    def test_draft_write_failure_removes_partial_directory(self):
        sys.path.insert(0, str(SCRIPT.parent))
        try:
            import begin_units
            import roster_store
        finally:
            sys.path.remove(str(SCRIPT.parent))

        def boom(*_args):
            raise OSError("disk full")

        out = io.StringIO()
        with (
            mock.patch.object(roster_store, "write_draft", boom),
            contextlib.redirect_stdout(out),
        ):
            code = begin_units.run_cli([str(self.root)])
        self.assertEqual(code, 1)
        self.assertIn("errors", json.loads(out.getvalue()))
        self.assertEqual(list(self.base.iterdir()), [])
