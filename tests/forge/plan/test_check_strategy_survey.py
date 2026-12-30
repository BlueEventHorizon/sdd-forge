#!/usr/bin/env python3
"""check_strategy_survey.py の契約テスト。

実装戦略書の「調査した範囲」節が、入力のすべての文書と逆引きを記録しているかを、
記録の欠けとして検出することを検証する。検査が完了すれば、欠けがあっても終了コードは 0 である。
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests import REPO_ROOT

SCRIPT = (
    REPO_ROOT / "plugins" / "forge" / "scripts" / "plan" / "check_strategy_survey.py"
)


def run(*args):
    completed = subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
    )
    payload = json.loads(completed.stdout) if completed.stdout.strip() else None
    return completed.returncode, payload


class CheckStrategySurveyTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.strategy = self.root / "plan" / "foo_strategy.md"
        self.strategy.parent.mkdir(parents=True)
        self.req = self.root / "requirements" / "REQ-001_foo_spec.md"
        self.des = self.root / "design" / "DES-001_foo_design.md"

    def tearDown(self):
        self._tmp.cleanup()

    def _survey(self, *docs, reverse_lookup=True, state="読んだ"):
        """「調査した範囲」節を持つ戦略書の本文を作る（docs は記録する文書のパス）。"""
        rows = "".join(f"| {Path(d).name} | {state} |\n" for d in docs)
        if reverse_lookup:
            rows += "| 逆引き: foo（plugins/） | 該当なし |\n"
        return f"# foo 実装戦略\n\n## 調査した範囲\n\n| 対象 | 状態 |\n| --- | --- |\n{rows}\n## アプローチ\n"

    def _check(self, text, *docs):
        self.strategy.write_text(text, encoding="utf-8")
        args = ["--strategy", str(self.strategy)]
        for doc in docs:
            args += ["--doc", str(doc)]
        return run(*args)

    def test_complete_when_every_doc_and_reverse_lookup_are_recorded(self):
        code, payload = self._check(
            self._survey(self.req, self.des), self.req, self.des
        )
        self.assertEqual(code, 0)
        self.assertEqual(payload, {"complete": True, "missing": []})

    def test_missing_doc_is_reported_with_exit_zero(self):
        """欠けが見つかっても、検査そのものは完了しているので 0 で返す。"""
        code, payload = self._check(self._survey(self.des), self.req, self.des)
        self.assertEqual(code, 0)
        self.assertFalse(payload["complete"])
        self.assertEqual(len(payload["missing"]), 1)
        self.assertIn(str(self.req), payload["missing"][0])

    def test_missing_section_is_reported(self):
        """調査した範囲を残していない戦略書は、読んだのか読み飛ばしたのかを区別できない。"""
        code, payload = self._check("# foo 実装戦略\n", self.des)
        self.assertEqual(code, 0)
        self.assertFalse(payload["complete"])
        self.assertIn("調査した範囲", payload["missing"][0])

    def test_row_without_state_is_not_a_record(self):
        """文書名があるだけで状態（読んだ / 読めなかった）が無い行は、記録とみなさない。"""
        code, payload = self._check(self._survey(self.des, state="あとで"), self.des)
        self.assertEqual(code, 0)
        self.assertFalse(payload["complete"])

    def test_unreadable_doc_is_accepted_when_recorded(self):
        """読めなかった文書は、読めなかったと記録すれば欠けにならない（読んだことにはしない）。"""
        code, payload = self._check(
            self._survey(self.des, state="読めなかった"), self.des
        )
        self.assertEqual(code, 0)
        self.assertTrue(payload["complete"])

    def test_reverse_lookup_record_is_required(self):
        """逆引きは、該当なしも記録させる。"""
        code, payload = self._check(
            self._survey(self.des, reverse_lookup=False), self.des
        )
        self.assertEqual(code, 0)
        self.assertFalse(payload["complete"])
        self.assertIn("逆引き", payload["missing"][0])

    def test_text_outside_the_section_is_ignored(self):
        """節の外に文書名があっても、記録とみなさない。"""
        text = (
            "# foo 実装戦略\n\n## 調査した範囲\n\n| 逆引き | 該当なし |\n\n"
            f"## 本文\n\n{self.des.name} 読んだ\n"
        )
        code, payload = self._check(text, self.des)
        self.assertEqual(code, 0)
        self.assertFalse(payload["complete"])

    def test_non_ascii_file_name_is_matched(self):
        doc = self.root / "requirements" / "REQ-002_検索履歴_spec.md"
        code, payload = self._check(self._survey(doc), doc)
        self.assertEqual(code, 0)
        self.assertTrue(payload["complete"])

    def test_unreadable_strategy_is_an_error(self):
        """戦略書を読めないときは、検査が完了していない。errors を配列で返す。"""
        code, payload = run("--strategy", str(self.strategy), "--doc", str(self.des))
        self.assertEqual(code, 1)
        self.assertIsInstance(payload["errors"], list)
        self.assertEqual(len(payload["errors"]), 1)
        self.assertNotIn("complete", payload)

    def test_doc_is_required(self):
        """入力の文書が 1 件も無い呼び出しは、引数エラーになる。"""
        self.strategy.write_text(self._survey(), encoding="utf-8")
        completed = subprocess.run(
            [sys.executable, str(SCRIPT), "--strategy", str(self.strategy)],
            capture_output=True,
            text=True,
        )
        self.assertEqual(completed.returncode, 2)


if __name__ == "__main__":
    unittest.main()
