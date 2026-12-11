#!/usr/bin/env python3
"""measure_files.py の契約テスト（DES-094 §10.3・§10.7）。

- 文字数（バイト数でなく）の合計と、基準の境界（超えない・ちょうど・超える）の判定
- references を渡さないとき references_chars が 0・references_over が false
- 読めない・UTF-8 でない・相対パスのものを、すべて errors に並べて exit 1
- 何も書かない（読み取りだけ）
"""

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests import REPO_ROOT

MEASURE = (
    REPO_ROOT
    / "plugins"
    / "forge"
    / "skills"
    / "review"
    / "scripts"
    / "measure_files.py"
)

_spec = importlib.util.spec_from_file_location("measure_files", MEASURE)
measure_files = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(measure_files)
OWNED_LIMIT = measure_files.OWNED_LIMIT_CHARS
REFERENCES_LIMIT = measure_files.REFERENCES_LIMIT_CHARS


def run(*args):
    completed = subprocess.run(
        [sys.executable, str(MEASURE), *args], capture_output=True, text=True
    )
    payload = json.loads(completed.stdout) if completed.stdout.strip() else None
    return completed.returncode, payload


def snapshot(root):
    return {
        str(p.relative_to(root)): (p.read_bytes() if p.is_file() else None)
        for p in sorted(root.rglob("*"))
    }


class MeasureFilesTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()

    def tearDown(self):
        self._tmp.cleanup()

    def make(self, name, text):
        f = self.root / name
        f.write_text(text, encoding="utf-8", newline="")
        return str(f)

    def test_counts_chars_not_bytes_and_sums_per_group(self):
        a = self.make("a.md", "あいう")
        b = self.make("b.md", "xy")
        c = self.make("c.md", "日本語テキスト")
        code, payload = run("--owned", a, b, "--references", c)
        self.assertEqual(code, 0)
        self.assertEqual(
            payload["files"],
            [
                {"path": a, "chars": 3},
                {"path": b, "chars": 2},
                {"path": c, "chars": 7},
            ],
        )
        self.assertEqual(payload["owned_chars"], 5)
        self.assertEqual(payload["references_chars"], 7)
        self.assertFalse(payload["owned_over"])
        self.assertFalse(payload["references_over"])

    def test_newlines_counted_as_is(self):
        a = self.make("a.md", "a\r\nb\n")
        code, payload = run("--owned", a)
        self.assertEqual((code, payload["owned_chars"]), (0, 5))

    def test_owned_boundary(self):
        for size, expected in (
            (OWNED_LIMIT - 1, False),
            (OWNED_LIMIT, False),
            (OWNED_LIMIT + 1, True),
        ):
            with self.subTest(size=size):
                f = self.make("o.md", "あ" * size)
                code, payload = run("--owned", f)
                self.assertEqual(code, 0)
                self.assertEqual(payload["owned_chars"], size)
                self.assertEqual(payload["owned_over"], expected)
                self.assertFalse(payload["references_over"])

    def test_references_boundary(self):
        o = self.make("o.md", "x")
        for size, expected in (
            (REFERENCES_LIMIT - 1, False),
            (REFERENCES_LIMIT, False),
            (REFERENCES_LIMIT + 1, True),
        ):
            with self.subTest(size=size):
                f = self.make("r.md", "あ" * size)
                code, payload = run("--owned", o, "--references", f)
                self.assertEqual(code, 0)
                self.assertEqual(payload["references_chars"], size)
                self.assertEqual(payload["references_over"], expected)
                self.assertFalse(payload["owned_over"])

    def test_limits_are_the_decided_value(self):
        self.assertEqual(OWNED_LIMIT, 140749)
        self.assertEqual(REFERENCES_LIMIT, 140749)

    def test_without_references(self):
        a = self.make("a.md", "abc")
        code, payload = run("--owned", a)
        self.assertEqual(code, 0)
        self.assertEqual(payload["references_chars"], 0)
        self.assertFalse(payload["references_over"])

    def test_same_path_in_both_groups_counts_in_each(self):
        a = self.make("a.md", "abcd")
        code, payload = run("--owned", a, "--references", a)
        self.assertEqual(code, 0)
        self.assertEqual(len(payload["files"]), 2)
        self.assertEqual(payload["owned_chars"], 4)
        self.assertEqual(payload["references_chars"], 4)

    def test_unreadable_files_are_all_listed(self):
        ok = self.make("ok.md", "ok")
        bad = self.root / "bad.md"
        bad.write_bytes(b"\xff\xfe\x80")
        missing = str(self.root / "missing.md")
        directory = str(self.root)
        code, payload = run("--owned", ok, str(bad), "--references", missing, directory)
        self.assertEqual(code, 1)
        self.assertEqual(set(payload), {"errors"})
        text = "\n".join(payload["errors"])
        self.assertEqual(len(payload["errors"]), 3)
        for p in (str(bad), missing, directory):
            self.assertIn(p, text)

    def test_relative_path_is_error(self):
        code, payload = run("--owned", "rel/a.md")
        self.assertEqual(code, 1)
        self.assertIn("rel/a.md", "\n".join(payload["errors"]))

    def test_missing_owned_is_argument_error(self):
        code, _ = run()
        self.assertEqual(code, 2)

    def test_read_only(self):
        a = self.make("a.md", "あいう")
        b = self.make("b.md", "xyz")
        before = snapshot(self.root)
        code, _ = run("--owned", a, "--references", b)
        self.assertEqual(code, 0)
        self.assertEqual(snapshot(self.root), before)
        code, _ = run("--owned", str(self.root / "none.md"))
        self.assertEqual(code, 1)
        self.assertEqual(snapshot(self.root), before)


if __name__ == "__main__":
    unittest.main()
