#!/usr/bin/env python3
"""版数を書き換えるラッパーが、書き換えた箇所以外の改行を変えないことを確かめる。

実行:
  python3 -m unittest tests.forge.update-version.test_newline_preservation -v
"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests import REPO_ROOT

SCRIPTS = REPO_ROOT / "plugins" / "forge" / "skills" / "update-version" / "scripts"

JSON_BEFORE = b'{\r\n  "name": "x",\r\n  "version": "1.0.0"\r\n}\r\n'
JSON_AFTER = b'{\r\n  "name": "x",\r\n  "version": "1.0.1"\r\n}\r\n'
# 改行が混在し、日本語を含む
TEXT_BEFORE = "# 題\r\nfoo\nfoo version 1.0.0\r\n末尾".encode()
TEXT_AFTER = "# 題\r\nfoo\nfoo version 1.0.1\r\n末尾".encode()


class NewlinePreservationTest(unittest.TestCase):
    def _run(self, script, before, *extra):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "f"
            target.write_bytes(before)
            result = subprocess.run(
                [sys.executable, str(SCRIPTS / script), str(target), "1.0.0", "1.0.1"]
                + list(extra),
                capture_output=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            return target.read_bytes()

    def test_main_version(self):
        after = self._run("update_main_version.py", JSON_BEFORE, "version")
        self.assertEqual(after, JSON_AFTER)

    def test_required_dependent(self):
        after = self._run("update_required_dependent.py", JSON_BEFORE)
        self.assertEqual(after, JSON_AFTER)

    def test_optional_dependent(self):
        after = self._run("update_optional_dependent.py", JSON_BEFORE)
        self.assertEqual(after, JSON_AFTER)

    def test_required_filtered(self):
        after = self._run("update_required_filtered.py", TEXT_BEFORE, "foo version")
        self.assertEqual(after, TEXT_AFTER)

    def test_optional_filtered(self):
        after = self._run("update_optional_filtered.py", TEXT_BEFORE, "foo version")
        self.assertEqual(after, TEXT_AFTER)


if __name__ == "__main__":
    unittest.main()
