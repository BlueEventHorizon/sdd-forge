#!/usr/bin/env python3
"""delete_units.py の契約テスト（DES-094 §10.3・§10.4.4・§10.7）。

- 全単位の保持物と roster_id の置き場が消える（下書きだけのときも消える）
- 置き場が無くても成功する（空の JSON・exit 0）
- 一部の単位を削除できないとき、残りを続けて削除し、置き場を残して exit 1、errors に残りが並ぶ。
  再実行で残りが消える
- roster.json・roster_draft.json が壊れているとき、何も削除せず exit 1
- 不正な roster_id は何も削除せず exit 1
"""

import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests import REPO_ROOT

SCRIPTS = REPO_ROOT / "plugins" / "forge" / "skills" / "review" / "scripts"
DELETE = SCRIPTS / "delete_units.py"


def run(*args):
    completed = subprocess.run(
        [sys.executable, str(DELETE), *args], capture_output=True, text=True
    )
    payload = json.loads(completed.stdout) if completed.stdout.strip() else None
    return completed.returncode, payload


class DeleteUnitsTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.base = self.root / ".temp" / "forge" / "review"
        self.rid = "roster-1"
        self.dir = self.base / self.rid
        self.dir.mkdir(parents=True)
        self.review_ids = ["rev-a", "rev-b", "rev-c"]
        for review_id in self.review_ids:
            unit_dir = self.base / review_id
            (unit_dir / "1").mkdir(parents=True)
            (unit_dir / "1" / "findings.json").write_text("{}", encoding="utf-8")

    def tearDown(self):
        for path in self.base.rglob("*"):
            if path.is_dir():
                os.chmod(path, 0o755)
        self._tmp.cleanup()

    def publish(self):
        units = [
            {"unit_index": i + 1, "review_id": rid, "owned": ["/x"]}
            for i, rid in enumerate(self.review_ids)
        ]
        (self.dir / "roster.json").write_text(
            json.dumps({"units": units}), encoding="utf-8"
        )

    def make_draft(self, text='{"units": []}'):
        (self.dir / "roster_draft.json").write_text(text, encoding="utf-8")

    def delete(self, rid=None):
        return run(str(self.root), rid if rid is not None else self.rid)

    def block_deletion(self, review_id):
        """review_id の置き場を、削除できない状態にする（中のディレクトリを書き込み不可にする）。"""
        locked = self.base / review_id / "1"
        os.chmod(locked, stat.S_IRUSR | stat.S_IXUSR)

    def unblock(self, review_id):
        os.chmod(self.base / review_id / "1", 0o755)

    def can_block(self):
        probe = self.base / "rev-a" / "1"
        self.block_deletion("rev-a")
        try:
            return not os.access(probe, os.W_OK)
        finally:
            self.unblock("rev-a")

    def test_deletes_all_units_and_roster_dir(self):
        self.publish()
        self.assertEqual(self.delete(), (0, {}))
        for review_id in self.review_ids:
            self.assertFalse((self.base / review_id).exists())
        self.assertFalse(self.dir.exists())

    def test_published_with_leftover_draft_deletes_all(self):
        self.publish()
        self.make_draft("not json")
        self.assertEqual(self.delete(), (0, {}))
        self.assertFalse(self.dir.exists())
        for review_id in self.review_ids:
            self.assertFalse((self.base / review_id).exists())

    def test_succeeds_when_roster_dir_missing(self):
        self.dir.rmdir()
        self.assertEqual(self.delete(), (0, {}))
        for review_id in self.review_ids:
            self.assertTrue((self.base / review_id).exists())

    def test_deletes_draft_only(self):
        self.make_draft()
        self.assertFalse((self.dir / "roster.json").exists())
        self.assertEqual(self.delete(), (0, {}))
        self.assertFalse(self.dir.exists())

    def test_does_not_touch_other_rosters(self):
        self.publish()
        other = self.base / "roster-2"
        other.mkdir()
        self.assertEqual(self.delete(), (0, {}))
        self.assertTrue(other.exists())

    def test_partial_failure_continues_keeps_roster_and_rerun_deletes_rest(self):
        if not self.can_block():
            self.skipTest("書き込み権限を外しても削除を阻めない環境（root 等）")
        self.publish()
        self.block_deletion("rev-b")
        code, payload = self.delete()
        self.assertEqual(code, 1)
        joined = "\n".join(payload["errors"])
        self.assertIn("rev-b", joined)
        self.assertNotIn("review_id=rev-a", joined)
        self.assertNotIn("review_id=rev-c", joined)
        self.assertFalse((self.base / "rev-a").exists())
        self.assertTrue((self.base / "rev-b").exists())
        self.assertFalse((self.base / "rev-c").exists())
        self.assertTrue((self.dir / "roster.json").exists())

        self.unblock("rev-b")
        self.assertEqual(self.delete(), (0, {}))
        self.assertFalse((self.base / "rev-b").exists())
        self.assertFalse(self.dir.exists())

    def test_broken_roster_deletes_nothing(self):
        (self.dir / "roster.json").write_text("{broken", encoding="utf-8")
        code, payload = self.delete()
        self.assertEqual(code, 1)
        self.assertIn("errors", payload)
        self.assertTrue(self.dir.exists())
        for review_id in self.review_ids:
            self.assertTrue((self.base / review_id).exists())

    def test_roster_without_units_array_deletes_nothing(self):
        (self.dir / "roster.json").write_text('{"x": 1}', encoding="utf-8")
        code, payload = self.delete()
        self.assertEqual(code, 1)
        self.assertTrue(self.dir.exists())

    def test_unit_without_review_id_deletes_nothing(self):
        (self.dir / "roster.json").write_text(
            json.dumps({"units": [{"unit_index": 1, "owned": ["/x"]}]}),
            encoding="utf-8",
        )
        code, payload = self.delete()
        self.assertEqual(code, 1)
        self.assertTrue(self.dir.exists())
        for review_id in self.review_ids:
            self.assertTrue((self.base / review_id).exists())

    def test_broken_draft_deletes_nothing(self):
        self.make_draft("{broken")
        code, payload = self.delete()
        self.assertEqual(code, 1)
        self.assertIn("errors", payload)
        self.assertTrue(self.dir.exists())
        self.assertTrue((self.dir / "roster_draft.json").exists())

    def test_rejects_invalid_roster_id(self):
        for bad in ("..", "a/b", "."):
            code, payload = self.delete(rid=bad)
            self.assertEqual(code, 1, bad)
            self.assertIn("errors", payload)
        for review_id in self.review_ids:
            self.assertTrue((self.base / review_id).exists())
        self.assertTrue(self.dir.exists())


if __name__ == "__main__":
    unittest.main()
