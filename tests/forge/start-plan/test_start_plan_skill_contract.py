"""start-plan の SKILL.md の契約テスト。

常駐レビュアーを終わらせる 2 つの呼び方を、書かれたとおりに実行し、引数が合うことを確かめる。
"""

import json
import tempfile
import unittest
from pathlib import Path

from tests.forge.documented_commands import (
    PLUGIN_ROOT,
    CommandRunner,
    documented_lines,
)

SKILL_PATH = PLUGIN_ROOT / "skills" / "start-plan" / "SKILL.md"


class FinishReviewerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        text = SKILL_PATH.read_text(encoding="utf-8")
        cls.before, _, cls.after = text.partition("### 完了案内")
        cls.finish = [
            line
            for line in documented_lines(cls.before)
            if "resident_reviewer.py" in line
        ]

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.runner = CommandRunner(Path(tmp.name).resolve(), "start-plan")

    def run_all(self):
        results = []
        for line in self.finish:
            code, payload, stderr = self.runner.run(line)
            self.assertEqual(code, 0, f"{payload}{stderr}")
            results.append(payload)
        return results

    def test_both_reviewers_are_finished_before_the_completion_guide(self):
        self.assertEqual(len(self.finish), 2)
        self.assertNotIn("resident_reviewer.py", self.after)
        records = self.runner.root / ".temp/forge/review"
        records.mkdir(parents=True)
        for backend in ("claude", "codex"):
            (records / f"resident_{backend}.json").write_text(
                json.dumps({"conversation_id": f"{backend}-1", "thread": 5}),
                encoding="utf-8",
            )
        session = {
            "id": "claude-1",
            "kind": "background",
            "name": "forge-reviewer-sample",
            "cwd": str(self.runner.root),
            "status": "idle",
        }
        self.runner.set_state("claude", {"sessions": [session], "statuses": {}})

        results = self.run_all()
        self.assertEqual({r["backend"] for r in results}, {"claude", "codex"})
        self.assertIn(["stop", "claude-1"], self.runner.calls("claude"))
        for path in records.glob("resident_*.json"):
            record = json.loads(path.read_text(encoding="utf-8"))
            self.assertNotIn("conversation_id", record)
            self.assertEqual(record["thread"], 5)

    def test_does_nothing_when_no_reviewer_was_used(self):
        self.assertEqual([r["stopped"] for r in self.run_all()], [False, False])


if __name__ == "__main__":
    unittest.main()
