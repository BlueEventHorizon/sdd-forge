"""scripts/newline.py のテスト。"""

import sys
import unittest

from tests import REPO_ROOT

sys.path.insert(0, str(REPO_ROOT / "plugins" / "forge" / "scripts"))
from newline import detect_newline  # noqa: E402


class DetectNewlineTest(unittest.TestCase):
    def test_detects_first_newline(self):
        cases = {"a\r\nb\n": "\r\n", "a\nb\r\n": "\n", "a": "\n", "": "\n", "\na": "\n"}
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(detect_newline(text), expected)


if __name__ == "__main__":
    unittest.main()
