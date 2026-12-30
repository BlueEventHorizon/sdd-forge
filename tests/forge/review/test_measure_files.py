#!/usr/bin/env python3
"""measure_files.py の契約テスト（DES-066 §3.15・§6）。

- 持ち分の文字数（バイト数でなく）の合計と、基準の境界（超えない・ちょうど・超える）の判定
- 参照は DLID で指し、行の範囲の文字数で数える。パスで指す参照は受け付けない
- 参照を渡さないとき references_chars が 0・references_over が false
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

    def test_counts_chars_not_bytes_and_sums_owned(self):
        a = self.make("a.md", "あいう")
        b = self.make("b.md", "xy")
        code, payload = run("--owned", a, b)
        self.assertEqual(code, 0)
        self.assertEqual(
            payload["files"], [{"path": a, "chars": 3}, {"path": b, "chars": 2}]
        )
        self.assertEqual(payload["owned_chars"], 5)
        self.assertEqual(payload["references_chars"], 0)
        self.assertEqual(payload["reference_ids"], [])
        self.assertFalse(payload["owned_over"])
        self.assertFalse(payload["references_over"])

    def test_path_references_options_are_not_accepted(self):
        a = self.make("a.md", "abc")
        for option in ("--references", "--reference-candidates"):
            with self.subTest(option=option):
                code, _ = run("--owned", a, option, a)
                self.assertEqual(code, 2)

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

    def test_limits_are_the_decided_value(self):
        self.assertEqual(OWNED_LIMIT, 140749)
        self.assertEqual(REFERENCES_LIMIT, 140749)

    def test_without_references(self):
        a = self.make("a.md", "abc")
        code, payload = run("--owned", a)
        self.assertEqual(code, 0)
        self.assertEqual(payload["references_chars"], 0)
        self.assertFalse(payload["references_over"])

    def test_unreadable_files_are_all_listed(self):
        ok = self.make("ok.md", "ok")
        bad = self.root / "bad.md"
        bad.write_bytes(b"\xff\xfe\x80")
        missing = str(self.root / "missing.md")
        directory = str(self.root)
        code, payload = run("--owned", ok, str(bad), missing, directory)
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
        code, _ = run("--owned", a, b)
        self.assertEqual(code, 0)
        self.assertEqual(snapshot(self.root), before)
        code, _ = run("--owned", str(self.root / "none.md"))
        self.assertEqual(code, 1)
        self.assertEqual(snapshot(self.root), before)


class MeasureReferenceIdsTest(unittest.TestCase):
    """DLID で指す参照を、行の範囲の文字数で数える。"""

    DOC = "# T\n\n## A\n\naaa\n\n### A1\n\nbb\n\n## B\n\ncccc\n"

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.owned = self.make("src/o.py", "x")
        self.doc = self.make("docs/d.md", self.DOC)

    def tearDown(self):
        self._tmp.cleanup()

    def make(self, name, text):
        f = self.root / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding="utf-8", newline="")
        return str(f)

    def located(self, *items):
        f = self.root / "located.json"
        f.write_text(
            json.dumps({"items": list(items), "problems": []}), encoding="utf-8"
        )
        return str(f)

    @staticmethod
    def item(dlid, start, end, path="docs/d.md", located=True):
        return {
            "dlid": dlid,
            "status": "resolved",
            "kind": "section",
            "path": path,
            "heading": dlid,
            "located": located,
            "start_line": start if located else None,
            "end_line": end if located else None,
            "recorded_paths": [],
        }

    def measure(self, located_file, *extra, owned=None):
        return run(
            "--owned",
            *(owned or [self.owned]),
            "--project-root",
            str(self.root),
            "--located-file",
            located_file,
            *extra,
        )

    def test_counts_only_the_line_range(self):
        # "## B" の節は 11〜13 行目: "## B\n" + "\n" + "cccc\n"
        code, payload = self.measure(self.located(self.item("dl-b", 11, 13)))
        self.assertEqual(code, 0)
        self.assertEqual(payload["reference_ids"], ["dl-b"])
        self.assertEqual(payload["references_chars"], len("## B\n\ncccc\n"))
        self.assertEqual(
            payload["reference_id_files"],
            [{"path": self.doc, "chars": 11, "ranges": [[11, 13]]}],
        )
        self.assertFalse(payload["references_over"])

    def test_overlapping_parent_and_child_are_counted_once(self):
        # "## A" は 3〜10 行目、その子 "### A1" は 7〜10 行目
        code, payload = self.measure(
            self.located(self.item("dl-a", 3, 10), self.item("dl-a1", 7, 10))
        )
        self.assertEqual(code, 0)
        self.assertEqual(payload["reference_ids"], ["dl-a", "dl-a1"])
        self.assertEqual(
            payload["references_chars"], len("## A\n\naaa\n\n### A1\n\nbb\n\n")
        )
        self.assertEqual(payload["reference_id_files"][0]["ranges"], [[3, 10]])

    def test_ids_inside_owned_files_are_dropped(self):
        code, payload = self.measure(
            self.located(self.item("dl-a", 3, 10), self.item("dl-b", 11, 13)),
            owned=[self.owned, self.doc],
        )
        self.assertEqual(code, 0)
        self.assertEqual(payload["reference_ids"], [])
        self.assertEqual(payload["references_chars"], 0)

    def test_reference_ids_selects_a_subset_in_given_order(self):
        located = self.located(self.item("dl-a", 3, 10), self.item("dl-b", 11, 13))
        code, payload = self.measure(located, "--reference-ids", "dl-b")
        self.assertEqual(code, 0)
        self.assertEqual(payload["reference_ids"], ["dl-b"])
        self.assertEqual(payload["references_chars"], 11)

    def test_references_boundary(self):
        for size, expected in (
            (REFERENCES_LIMIT - 1, False),
            (REFERENCES_LIMIT, False),
            (REFERENCES_LIMIT + 1, True),
        ):
            with self.subTest(size=size):
                self.make("docs/big.md", "あ" * size)
                code, payload = self.measure(
                    self.located(self.item("dl-big", 1, 1, path="docs/big.md"))
                )
                self.assertEqual(code, 0)
                self.assertEqual(payload["references_chars"], size)
                self.assertEqual(payload["references_over"], expected)
                self.assertFalse(payload["owned_over"])

    def test_unlocated_id_is_error(self):
        code, payload = self.measure(
            self.located(self.item("dl-gone", None, None, located=False))
        )
        self.assertEqual(code, 1)
        self.assertIn("dl-gone", payload["errors"][0])

    def test_unknown_reference_id_is_error(self):
        located = self.located(self.item("dl-b", 11, 13))
        code, payload = self.measure(located, "--reference-ids", "dl-zzz")
        self.assertEqual(code, 1)
        self.assertIn("dl-zzz", payload["errors"][0])

    def test_located_file_needs_project_root(self):
        code, payload = run(
            "--owned",
            self.owned,
            "--located-file",
            self.located(self.item("dl-b", 11, 13)),
        )
        self.assertEqual(code, 1)
        self.assertIn("--project-root", payload["errors"][0])

    def test_unreadable_located_file_is_error(self):
        code, payload = self.measure(str(self.root / "none.json"))
        self.assertEqual(code, 1)
        self.assertTrue(payload["errors"])

    def test_read_only(self):
        located = self.located(self.item("dl-b", 11, 13))
        before = snapshot(self.root)
        self.measure(located)
        self.assertEqual(snapshot(self.root), before)


if __name__ == "__main__":
    unittest.main()
