#!/usr/bin/env python3
"""locate_resolved_ids.py（識別子の解決結果に行の範囲を付けて置く CLI）のテスト。

実行:
  python3 -m unittest tests.forge.doc_backend.test_locate_resolved_ids -v
"""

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
    / "scripts"
    / "doc_backend"
    / "locate_resolved_ids.py"
)

REQ = "docs/specs/f/requirements/REQ-001_x.md"
REQ_TEXT = """---
doc_link_id: dl-doc001
---

# Foo 要件定義書 dl-title1

## 機能要件 dl-fnc000

### FNC-001: Foo を作る dl-fnc001

本文 1

#### 補足 dl-sub001

### FNC-002: Bar を作る dl-fnc002

```markdown
### FNC-001: Foo を作る dl-fnc001
```

本文 2
"""


def _section(dlid, heading, path=REQ):
    return {
        "dlid": dlid,
        "status": "resolved",
        "kind": "section",
        "path": path,
        "heading": heading,
        "anchor": "x",
        "content_hash": "0",
        "content_hash_state": "recorded",
    }


class LocateCliTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name).resolve()
        self.place = self.root / ".temp" / "forge" / "resolve-db-ids"
        self.place.mkdir(parents=True)
        doc = self.root / REQ
        doc.parent.mkdir(parents=True)
        doc.write_text(REQ_TEXT, encoding="utf-8")
        self.lines = REQ_TEXT.splitlines()

    def write_input(self, payload, name="input-s1.json"):
        path = self.place / name
        text = (
            payload
            if isinstance(payload, str)
            else json.dumps(payload, ensure_ascii=False)
        )
        path.write_text(text, encoding="utf-8")
        return path

    def run_cli(self, input_path):
        return subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--project-root",
                str(self.root),
                "--input",
                str(input_path),
            ],
            capture_output=True,
            text=True,
        )

    def run_ok(self, results):
        input_path = self.write_input({"results": results})
        proc = self.run_cli(input_path)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        out = json.loads(proc.stdout)
        located = json.loads(Path(out["path"]).read_text(encoding="utf-8"))
        return out, located, input_path

    def line_of(self, text):
        return self.lines.index(text) + 1

    def test_section_gets_line_range(self):
        out, located, input_path = self.run_ok(
            [_section("dl-fnc001", "FNC-001: Foo を作る dl-fnc001")]
        )
        self.assertTrue(out["all_located"])
        self.assertEqual(out["problems"], [])
        item = located["items"][0]
        self.assertTrue(item["located"])
        self.assertEqual(
            item["start_line"], self.line_of("### FNC-001: Foo を作る dl-fnc001")
        )
        # 小節を含み、次の同位の見出しの手前まで
        self.assertEqual(
            item["end_line"], self.line_of("### FNC-002: Bar を作る dl-fnc002") - 1
        )
        self.assertEqual(item["path"], REQ)
        self.assertFalse(input_path.exists())
        self.assertEqual(Path(out["path"]).parent, self.place)

    def test_heading_in_code_block_is_not_counted(self):
        """コードブロックの中の同じ文字列の行は、見出しの重複として数えない"""
        out, located, _ = self.run_ok(
            [_section("dl-fnc001", "FNC-001: Foo を作る dl-fnc001")]
        )
        self.assertTrue(located["items"][0]["located"])

    def test_last_section_runs_to_end(self):
        _, located, _ = self.run_ok(
            [_section("dl-fnc002", "FNC-002: Bar を作る dl-fnc002")]
        )
        self.assertEqual(located["items"][0]["end_line"], len(self.lines))

    def test_document_covers_whole_file(self):
        _, located, _ = self.run_ok(
            [
                {
                    "dlid": "dl-doc001",
                    "status": "resolved",
                    "kind": "document",
                    "path": REQ,
                }
            ]
        )
        item = located["items"][0]
        self.assertEqual((item["start_line"], item["end_line"]), (1, len(self.lines)))
        self.assertIsNone(item["heading"])

    def test_missing_heading_is_a_problem(self):
        out, located, _ = self.run_ok(
            [_section("dl-gone01", "FNC-009: 無い dl-gone01")]
        )
        self.assertFalse(out["all_located"])
        self.assertFalse(located["items"][0]["located"])
        self.assertIsNone(located["items"][0]["start_line"])
        self.assertIn("dl-gone01", out["problems"][0])

    def test_duplicate_heading_is_a_problem(self):
        (self.root / REQ).write_text("# A dl-a\n\n# A dl-a\n", encoding="utf-8")
        out, located, _ = self.run_ok([_section("dl-a", "A dl-a")])
        self.assertFalse(located["items"][0]["located"])
        self.assertIn("複数", out["problems"][0])

    def test_unreadable_document_is_a_problem(self):
        out, _, _ = self.run_ok([_section("dl-x", "X dl-x", path="docs/none.md")])
        self.assertFalse(out["all_located"])
        self.assertIn("読めません", out["problems"][0])

    def test_path_outside_project_is_a_problem(self):
        out, _, _ = self.run_ok([_section("dl-x", "X dl-x", path="../outside.md")])
        self.assertIn("外", out["problems"][0])

    def test_unresolved_entries_pass_through(self):
        out, located, _ = self.run_ok(
            [
                {"dlid": "dl-none01", "kind": None, "status": "no_record"},
                {
                    "dlid": "dl-moved1",
                    "kind": "section",
                    "status": "not_at_recorded_path",
                    "recorded_paths": ["docs/old.md"],
                },
            ]
        )
        self.assertFalse(out["all_located"])
        self.assertEqual(
            [(i["dlid"], i["status"], i["located"]) for i in located["items"]],
            [
                ("dl-none01", "no_record", False),
                ("dl-moved1", "not_at_recorded_path", False),
            ],
        )
        self.assertEqual(located["items"][1]["recorded_paths"], ["docs/old.md"])
        self.assertEqual(len(out["problems"]), 2)

    def test_items_keep_input_order(self):
        _, located, _ = self.run_ok(
            [
                _section("dl-fnc002", "FNC-002: Bar を作る dl-fnc002"),
                _section("dl-fnc001", "FNC-001: Foo を作る dl-fnc001"),
            ]
        )
        self.assertEqual(
            [i["dlid"] for i in located["items"]], ["dl-fnc002", "dl-fnc001"]
        )

    def test_input_outside_place_is_rejected(self):
        path = self.root / "input.json"
        path.write_text(json.dumps({"results": []}), encoding="utf-8")
        proc = self.run_cli(path)
        self.assertEqual(proc.returncode, 1)
        self.assertTrue(json.loads(proc.stdout)["errors"])
        self.assertTrue(path.exists())

    def test_malformed_input_is_rejected_and_kept(self):
        for payload in (
            "not json",
            {"results": "x"},
            {"results": [{"dlid": "dl-a", "status": "bogus"}]},
            {
                "results": [
                    {
                        "dlid": "dl-a",
                        "status": "resolved",
                        "kind": "section",
                        "path": REQ,
                    }
                ]
            },
        ):
            with self.subTest(payload=payload):
                path = self.write_input(payload)
                proc = self.run_cli(path)
                self.assertEqual(proc.returncode, 1, proc.stdout)
                self.assertTrue(json.loads(proc.stdout)["errors"])
                self.assertTrue(path.exists())

    def test_missing_argument_exit_2(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT)], capture_output=True, text=True
        )
        self.assertEqual(proc.returncode, 2)


if __name__ == "__main__":
    unittest.main()
