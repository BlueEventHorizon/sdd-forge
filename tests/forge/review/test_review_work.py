"""review_work.py（レビューの作業フォルダと対象の一覧）の単体テスト。"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests import REPO_ROOT

SCRIPTS = REPO_ROOT / "plugins" / "forge" / "skills" / "review" / "scripts"


class ReviewWorkTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.area = self.root / ".temp" / "forge" / "review"
        self.work = self.area / "work_s-1"
        self.targets = self.work / "targets.json"

    def run_cli(self, command, session="s-1", stdin=""):
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS / "review_work.py"), command]
            + ["--project-root", str(self.root), "--session", session],
            input=stdin,
            capture_output=True,
            encoding="utf-8",
        )
        payload = json.loads(proc.stdout)
        if proc.returncode != 0:
            self.assertEqual(list(payload), ["errors"])
            self.assertTrue(payload["errors"])
        return proc.returncode, payload

    def put(self, payload):
        return self.run_cli(
            "put-targets", stdin=json.dumps(payload, ensure_ascii=False)
        )

    def read_targets(self):
        return json.loads(self.targets.read_text(encoding="utf-8"))

    def test_begin_creates_the_work_dir(self):
        self.assertEqual(self.run_cli("begin"), (0, {"work_dir": str(self.work)}))
        self.assertEqual(list(self.work.iterdir()), [])

    def test_begin_keeps_a_remaining_work_dir_and_returns_3(self):
        self.run_cli("begin")
        self.put({"status": "ok", "files": ["a.md"]})
        (self.work / "signal.md").write_text("合図", encoding="utf-8")
        code, payload = self.run_cli("begin")
        self.assertEqual(code, 3)
        self.assertIn(str(self.work), payload["errors"][0])
        self.assertEqual(self.read_targets(), {"files": ["a.md"]})
        self.assertEqual((self.work / "signal.md").read_text(encoding="utf-8"), "合図")

    def test_begin_that_cannot_create_the_area_is_an_error(self):
        (self.root / ".temp").write_text("file", encoding="utf-8")
        self.assertEqual(self.run_cli("begin")[0], 1)

    def test_put_targets_writes_only_the_files(self):
        self.run_cli("begin")
        files = ["docs/日本語.md", "with space.md", 'q"uote.md', "line\nbreak.md"]
        listed = {"status": "ok", "mode": "files", "files": files, "warnings": []}
        self.assertEqual(
            self.put(listed), (0, {"targets_path": str(self.targets), "count": 4})
        )
        self.assertEqual(self.read_targets(), {"files": files})
        self.assertEqual(list(self.work.iterdir()), [self.targets])

    def test_put_targets_replaces_the_previous_list(self):
        self.run_cli("begin")
        self.put({"status": "ok", "files": ["a.md", "b.md"]})
        self.assertEqual(self.put({"status": "ok", "files": ["b.md"]})[1]["count"], 1)
        self.assertEqual(self.read_targets(), {"files": ["b.md"]})

    def test_put_targets_passes_on_the_reason_of_a_failed_listing(self):
        self.run_cli("begin")
        reason = "レビュー対象がありません"
        self.assertEqual(
            self.put({"status": "error", "files": [], "error": reason}),
            (1, {"errors": [reason]}),
        )
        self.assertFalse(self.targets.exists())

    def test_put_targets_rejects_unusable_input(self):
        self.run_cli("begin")
        for text in (
            "",
            "{broken",
            "[]",
            '{"status": "ok"}',
            '{"status": "ok", "files": "a.md"}',
            '{"status": "ok", "files": [1]}',
        ):
            with self.subTest(text=text):
                self.assertEqual(self.run_cli("put-targets", stdin=text)[0], 1)
                self.assertFalse(self.targets.exists())

    def test_put_targets_needs_the_work_dir(self):
        code, payload = self.put({"status": "ok", "files": ["a.md"]})
        self.assertEqual(code, 1)
        self.assertIn(str(self.work), payload["errors"][0])
        self.assertFalse(self.work.exists())

    def test_put_targets_accepts_the_output_of_resolve_targets(self):
        self.run_cli("begin")
        names = ["日本語 の 文書.md", "b.md"]
        for name in names:
            (self.root / name).write_text("x", encoding="utf-8")

        def listing(files):
            return subprocess.run(
                [sys.executable, str(SCRIPTS / "resolve_targets.py")]
                + ["--mode", "files", "--files", files]
                + ["--project-root", str(self.root)],
                capture_output=True,
                encoding="utf-8",
                check=True,
            ).stdout

        code, payload = self.run_cli("put-targets", stdin=listing(",".join(names)))
        self.assertEqual((code, payload["count"]), (0, 2))
        self.assertEqual(self.read_targets(), {"files": sorted(names)})
        code, payload = self.run_cli("put-targets", stdin=listing("missing.md"))
        self.assertEqual(code, 1)
        self.assertIn("missing.md", payload["errors"][0])

    def test_end_removes_only_its_own_work_dir(self):
        self.run_cli("begin")
        self.put({"status": "ok", "files": ["a.md"]})
        self.run_cli("begin", session="s-2")
        record = self.area / "resident_claude.json"
        record.write_text("{}", encoding="utf-8")
        self.assertEqual(self.run_cli("end"), (0, {"removed": True}))
        self.assertEqual(sorted(self.area.iterdir()), [record, self.area / "work_s-2"])
        self.assertEqual(self.run_cli("begin")[0], 0)

    def test_end_without_a_work_dir_does_nothing(self):
        self.assertEqual(self.run_cli("end"), (0, {"removed": False}))
        self.assertEqual(list(self.root.iterdir()), [])

    def test_end_that_cannot_remove_is_an_error(self):
        self.area.mkdir(parents=True)
        self.work.write_text("not a directory", encoding="utf-8")
        self.assertEqual(self.run_cli("end")[0], 1)
        self.assertTrue(self.work.exists())

    def test_invalid_session_is_rejected(self):
        for session in ("", "a/b", "/../../x", "a\\b"):
            for command in ("begin", "put-targets", "end"):
                with self.subTest(session=session, command=command):
                    code, payload = self.run_cli(command, session=session)
                    self.assertEqual(code, 1)
                    self.assertIn("--session", payload["errors"][0])
        self.assertEqual(list(self.root.iterdir()), [])

    def test_project_root_must_be_a_directory(self):
        self.root = self.root / "missing"
        for command in ("begin", "put-targets", "end"):
            self.assertEqual(self.run_cli(command)[0], 1)
        self.assertFalse(self.root.exists())


if __name__ == "__main__":
    unittest.main()
