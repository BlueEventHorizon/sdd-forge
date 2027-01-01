"""resolve_review_backend.py（使う AI の決定）の単体テスト。"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests import REPO_ROOT

SCRIPT = REPO_ROOT / "plugins/forge/skills/review/scripts" / "resolve_review_backend.py"

# 設定として受け付けない内容と、errors に載るべき語
BROKEN_SETTINGS = (
    ("review:\n  backend: [codex]\n", "2 行目"),
    ("review:\n\tbackend: codex\n", "2 行目"),
    ("review: codex\n", "mapping"),
    ("review:\n  - codex\n", "mapping"),
    ("review:\n  backned: codex\n", "backned"),
    ("review:\n  backend: codex\n  order: claude\n", "order"),
)


class ResolveReviewBackendTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def write_settings(self, text):
        path = self.root / ".claude" / ".forge.yaml"
        path.parent.mkdir(exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def run_cli(self, *args):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--project-root", str(self.root), *args],
            capture_output=True,
            encoding="utf-8",
        )
        return proc.returncode, json.loads(proc.stdout)

    def assert_resolved(self, backend, source, *args):
        # 全体を比べ、余分な項目が無いことも確かめる
        self.assertEqual(
            self.run_cli(*args), (0, {"backend": backend, "source": source})
        )

    def assert_error(self, *args):
        code, payload = self.run_cli(*args)
        self.assertEqual(code, 1)
        self.assertEqual(list(payload), ["errors"])
        (message,) = payload["errors"]
        return message

    def test_default_is_claude(self):
        self.assert_resolved("claude", "default")
        for text in ("other:\n  key: value\n", "review:\n", "# コメントだけ\n"):
            with self.subTest(text=text):
                self.write_settings(text)
                self.assert_resolved("claude", "default")

    def test_setting_is_used_without_the_argument(self):
        for backend in ("claude", "codex"):
            with self.subTest(backend=backend):
                self.write_settings(f"review:\n  backend: {backend}\n")
                self.assert_resolved(backend, "setting")

    def test_argument_beats_the_setting(self):
        self.assert_resolved("codex", "argument", "--backend", "codex")
        self.write_settings("review:\n  backend: codex\n")
        self.assert_resolved("claude", "argument", "--backend", "claude")

    def test_argument_does_not_question_the_value_of_the_setting(self):
        for value in ("agent-review", "mystery", "1", '""', ""):
            with self.subTest(value=value):
                self.write_settings(f"review:\n  backend: {value}\n")
                self.assert_resolved("codex", "argument", "--backend", "codex")

    def test_agent_review_is_rejected_with_the_remedy(self):
        message = self.assert_error("--backend", "agent-review")
        for word in ("--backend", "廃止", "claude", "codex"):
            self.assertIn(word, message)
        self.assertNotIn(".forge.yaml", message)

        self.write_settings("review:\n  backend: agent-review\n")
        message = self.assert_error()
        for word in (".forge.yaml", "廃止", "claude", "codex", "消して"):
            self.assertIn(word, message)
        self.assertNotIn("--backend", message)

    def test_unknown_argument_is_rejected_without_showing_the_value(self):
        self.write_settings("review:\n  backend: codex\n")
        for value in ("mystery", "", " ", "Claude"):
            with self.subTest(value=value):
                message = self.assert_error("--backend", value)
                for word in ("--backend", "claude", "codex"):
                    self.assertIn(word, message)
                self.assertNotIn(".forge.yaml", message)
                self.assertNotIn("mystery", message)
                self.assertNotIn("Claude", message)

    def test_unknown_setting_is_rejected_without_showing_the_value(self):
        for value in (" mystery", ' ""', " 12345", " true", "", "\n    - mystery"):
            with self.subTest(value=value):
                self.write_settings(f"review:\n  backend:{value}\n")
                message = self.assert_error()
                for word in (".forge.yaml", "review.backend", "claude", "codex"):
                    self.assertIn(word, message)
                self.assertNotIn("--backend", message)
                self.assertNotIn("mystery", message)
                self.assertNotIn("12345", message)

    def test_broken_settings_and_unknown_keys_stop_with_or_without_the_argument(self):
        for text, word in BROKEN_SETTINGS:
            for args in ((), ("--backend", "claude")):
                with self.subTest(text=text, args=args):
                    self.write_settings(text)
                    message = self.assert_error(*args)
                    self.assertIn(".forge.yaml", message)
                    self.assertIn(word, message)

    def test_project_root_must_exist(self):
        self.root = self.root / "missing"
        self.assertIn("missing", self.assert_error())


if __name__ == "__main__":
    unittest.main()
