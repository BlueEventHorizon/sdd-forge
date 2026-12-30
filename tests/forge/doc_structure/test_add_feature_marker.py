#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""add_feature_marker.py（差分 feature の一時マーカーの書き込み）のユニットテスト。"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests import REPO_ROOT

SCRIPT_DIR = os.path.join(REPO_ROOT, "plugins", "forge", "scripts", "doc_structure")
sys.path.insert(0, SCRIPT_DIR)
import add_feature_marker as afm
import feature_marker as fm

SCRIPT = os.path.join(SCRIPT_DIR, "add_feature_marker.py")


def write(directory, name, text):
    path = os.path.join(directory, name)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


class TestLoadMarkerLines(unittest.TestCase):
    def test_reads_the_single_definition(self):
        lines = afm.load_marker_lines()
        self.assertEqual(lines[0], "feature_type: temporary-feature")
        self.assertEqual(lines[1], "feature_note:")
        self.assertNotIn("---", [ln.strip() for ln in lines])


class TestAddMarker(unittest.TestCase):
    def test_adds_frontmatter_when_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write(tmp, "d.md", "# 見出し\n本文\n")
            result, errors = afm.add_marker(path)
            self.assertEqual(errors, [])
            self.assertEqual(result["action"], "added")
            text = read(path)
            self.assertTrue(text.startswith("---\nfeature_type: temporary-feature\n"))
            self.assertTrue(text.endswith("---\n\n# 見出し\n本文\n"))
            self.assertEqual(fm.classify_feature_marker(path), (True, None))

    def test_adds_inside_existing_frontmatter_and_keeps_other_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write(tmp, "d.md", "---\ndoc_link_id: DLID-abc\n---\n\n# 見出し\n")
            result, errors = afm.add_marker(path)
            self.assertEqual(errors, [])
            self.assertEqual(result["action"], "added")
            text = read(path)
            self.assertIn("doc_link_id: DLID-abc\n", text)
            self.assertEqual(text.count("---\n"), 2)
            self.assertTrue(text.endswith("---\n\n# 見出し\n"))
            self.assertEqual(fm.classify_feature_marker(path), (True, None))

    def test_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write(tmp, "d.md", "# 見出し\n")
            afm.add_marker(path)
            once = read(path)
            result, errors = afm.add_marker(path)
            self.assertEqual(errors, [])
            self.assertEqual(result["action"], "already")
            self.assertEqual(read(path), once)

    def test_undecidable_document_is_not_modified(self):
        with tempfile.TemporaryDirectory() as tmp:
            original = "---\nfeature_type: temporary-feture\n---\n# 見出し\n"
            path = write(tmp, "d.md", original)
            result, errors = afm.add_marker(path)
            self.assertIsNone(result)
            self.assertEqual(len(errors), 1)
            self.assertEqual(read(path), original)

    def test_unclosed_frontmatter_is_not_modified(self):
        with tempfile.TemporaryDirectory() as tmp:
            original = "---\ndoc_link_id: DLID-abc\n# 見出し\n"
            path = write(tmp, "d.md", original)
            result, errors = afm.add_marker(path)
            self.assertIsNone(result)
            self.assertEqual(read(path), original)

    def test_written_text_matches_section_1_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write(tmp, "d.md", "# 見出し\n")
            afm.add_marker(path)
            expected = "".join(f"{ln}\n" for ln in afm.load_marker_lines())
            self.assertIn(expected, read(path))

    def test_write_failure_is_reported_as_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            original = "# 見出し\n"
            path = write(tmp, "d.md", original)
            with mock.patch.object(
                Path, "write_text", side_effect=PermissionError(13, "Permission denied")
            ):
                result, errors = afm.add_marker(path)
            self.assertIsNone(result)
            self.assertEqual(len(errors), 1)
            self.assertIn("書き込みに失敗", errors[0])
            self.assertEqual(read(path), original)

    def test_revert_failure_is_reported_with_the_modified_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write(tmp, "d.md", "# 見出し\n")
            real_write = Path.write_text
            calls = []

            def write_then_fail(self_, *args, **kwargs):
                calls.append(1)
                if len(calls) == 1:
                    return real_write(self_, *args, **kwargs)
                raise PermissionError(13, "Permission denied")

            with (
                mock.patch.object(
                    fm,
                    "classify_feature_marker",
                    side_effect=[(False, None), (False, None)],
                ),
                mock.patch.object(Path, "write_text", write_then_fail),
            ):
                result, errors = afm.add_marker(path)
            self.assertIsNone(result)
            self.assertEqual(len(errors), 1)
            self.assertIn("取り消しにも失敗", errors[0])
            self.assertIn("書き換わった状態", errors[0])

    def test_reverts_when_verification_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            original = "---\ndoc_link_id: DLID-abc\n---\n\n# 見出し\n"
            path = write(tmp, "d.md", original)
            with mock.patch.object(
                fm,
                "classify_feature_marker",
                side_effect=[(False, None), (False, None)],
            ):
                result, errors = afm.add_marker(path)
            self.assertIsNone(result)
            self.assertEqual(len(errors), 1)
            self.assertIn("取り消しました", errors[0])
            self.assertEqual(read(path), original)

    def test_unreadable_section_1_1_is_an_error_and_not_modified(self):
        with tempfile.TemporaryDirectory() as tmp:
            original = "# 見出し\n"
            path = write(tmp, "d.md", original)
            broken = write(
                tmp, "format.md", "### 1.1 見出しだけで yaml ブロックが無い\n"
            )
            with mock.patch.object(afm, "_FORMAT_DOC", Path(broken)):
                result, errors = afm.add_marker(path)
            self.assertIsNone(result)
            self.assertEqual(len(errors), 1)
            self.assertIn("yaml ブロック", errors[0])
            self.assertEqual(read(path), original)

    def test_missing_file_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            result, errors = afm.add_marker(os.path.join(tmp, "none.md"))
            self.assertIsNone(result)
            self.assertEqual(len(errors), 1)


class TestCli(unittest.TestCase):
    def _run(self, *args):
        return subprocess.run(
            [sys.executable, SCRIPT, *args], capture_output=True, text=True
        )

    def test_success_exits_0_with_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write(tmp, "d.md", "# 見出し\n")
            proc = self._run(path)
            self.assertEqual(proc.returncode, 0)
            out = json.loads(proc.stdout)
            self.assertEqual(out["status"], "ok")
            self.assertEqual(out["action"], "added")

    def test_failure_exits_1_with_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = self._run(os.path.join(tmp, "none.md"))
            self.assertEqual(proc.returncode, 1)
            out = json.loads(proc.stdout)
            self.assertEqual(out["status"], "error")
            self.assertTrue(out["errors"])

    def test_missing_argument_exits_2(self):
        self.assertEqual(self._run().returncode, 2)


class TestNewlinePreservation(unittest.TestCase):
    def test_keeps_crlf(self):
        for before in (
            "# 見出し\r\n本文\r\n",
            "---\r\ndoc_link_id: x\r\n---\r\n本文\r\n",
        ):
            with self.subTest(before=before), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "d.md"
                path.write_bytes(before.encode())
                _, errors = afm.add_marker(str(path))
                self.assertEqual(errors, [])
                after = path.read_bytes()
                self.assertIn(b"feature_type: temporary-feature\r\n", after)
                self.assertEqual(after.count(b"\n"), after.count(b"\r\n"))


if __name__ == "__main__":
    unittest.main()
