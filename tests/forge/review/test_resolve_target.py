"""resolve_target.py: よく使う対象を、レビュアーに伝える文にする。"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests import REPO_ROOT

SCRIPT = REPO_ROOT / "plugins/forge/skills/review/scripts/resolve_target.py"


class ResolveTargetTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.git("init", "-b", "main")
        self.commit("a")

    def git(self, *args):
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
        command = ["git", "-C", str(self.root), *identity, *args]
        subprocess.run(command, check=True, capture_output=True)

    def commit(self, name):
        (self.root / name).write_text(name, encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-m", name)

    def resolve(self, *options, code=0):
        output = self.root / ".temp/target.txt"
        done = subprocess.run(
            [sys.executable, str(SCRIPT), "--project-root", str(self.root)]
            + ["--output", str(output), *options],
            capture_output=True,
            encoding="utf-8",
        )
        self.assertEqual(done.returncode, code, done.stdout + done.stderr)
        answer = json.loads(done.stdout)
        if code:
            self.assertFalse(output.exists())
            return answer["errors"][0]
        self.assertEqual(output.read_text(encoding="utf-8"), answer["target"])
        output.unlink()
        return answer["target"]

    def test_uncommitted_changes_come_first_when_nothing_is_said(self):
        self.git("checkout", "-b", "feature")
        self.commit("b")
        self.assertIn("`main` から分かれた後", self.resolve())
        (self.root / "new").write_text("x", encoding="utf-8")
        told = self.resolve()
        self.assertIn("commit していない変更すべて", told)
        self.assertIn("新しく作ったファイル", told)
        self.assertEqual(self.resolve("--diff"), told)

    def test_the_branch_sentence_names_both_branches_and_what_is_included(self):
        self.git("checkout", "-b", "develop")
        self.commit("b")
        self.git("checkout", "-b", "feature")
        self.commit("c")
        nearest = self.resolve("--branch")
        self.assertIn("`feature`", nearest)
        self.assertIn("`develop`", nearest)
        self.assertIn("まだ commit していない変更", nearest)
        self.assertIn("`main`", self.resolve("--branch", "main"))

    def test_a_branch_made_on_the_way_does_not_narrow_the_target(self):
        """取り込み済みの枝も、まだ取り込んでいない枝も、ベースにしない。"""
        self.git("checkout", "-b", "feature")
        self.commit("b")
        self.git("branch", "merged")
        self.git("checkout", "-b", "unmerged")
        self.commit("c")
        self.git("checkout", "feature")
        self.commit("d")
        self.assertIn("`main` から", self.resolve("--branch"))

    def test_without_an_integration_branch_the_nearest_one_is_used(self):
        self.git("branch", "-m", "trunk2")
        self.git("checkout", "-b", "feature")
        self.commit("b")
        self.git("branch", "child")
        self.assertIn("`trunk2` から", self.resolve("--branch"))

    def test_new_files_count_whatever_the_git_settings_are(self):
        self.git("config", "status.showUntrackedFiles", "no")
        (self.root / "new").write_text("x", encoding="utf-8")
        self.assertIn("commit していない変更すべて", self.resolve())

    def test_nothing_is_asked_when_there_is_no_change(self):
        self.git("checkout", "-b", "feature")
        for options in ((), ("--diff",), ("--branch",), ("--branch", "main")):
            with self.subTest(options=options):
                self.assertIn("変更がありません", self.resolve(*options, code=1))

    def test_an_unknown_base_is_not_replaced(self):
        self.commit("b")
        self.assertIn("nothing", self.resolve("--branch", "nothing", code=1))


if __name__ == "__main__":
    unittest.main()
