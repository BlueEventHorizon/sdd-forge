#!/usr/bin/env python3
"""advance_units.py の契約テスト（DES-094 §10.3・§10.4.3・§10.7）。

- 全単位が揃っているとき、全単位に次のラウンドの置き場ができ、次の round_number が返る
- 1 単位の所見・評価が正常に封緘されていないとき、何も進まず、問題が全部 errors に並ぶ
- 次のラウンドの置き場が既にある単位があるとき、何も進まず、既存の置き場を消さない
- advance_round.py の呼び出しが途中で失敗したとき、この呼び出しで作った置き場が削除される
- 単位の間で round_number が異なるとき、失敗し、作った置き場が削除される
- 不正な roster_id・壊れた一覧・一覧が無いときは何も作らず exit 1
"""

import contextlib
import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests import REPO_ROOT

SCRIPT = (
    REPO_ROOT
    / "plugins"
    / "forge"
    / "skills"
    / "review"
    / "scripts"
    / "advance_units.py"
)


def run(*args):
    completed = subprocess.run(
        [sys.executable, str(SCRIPT), *args], capture_output=True, text=True
    )
    payload = json.loads(completed.stdout) if completed.stdout.strip() else None
    return completed.returncode, payload


def load_module():
    spec = importlib.util.spec_from_file_location("advance_units_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class AdvanceUnitsTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.base = self.root / ".temp" / "forge" / "review"
        self.rid = "roster-1"
        self.ids = ["u1", "u2", "u3"]
        (self.base / self.rid).mkdir(parents=True)
        roster = {
            "units": [
                {"unit_index": i, "review_id": rid, "owned": ["/x"]}
                for i, rid in enumerate(self.ids, start=1)
            ]
        }
        (self.base / self.rid / "roster.json").write_text(
            json.dumps(roster), encoding="utf-8"
        )
        for rid in self.ids:
            (self.base / rid / "1").mkdir(parents=True)
            self.seal(rid)

    def tearDown(self):
        self._tmp.cleanup()

    def seal(self, rid, findings_exit="0", evaluations_exit="0"):
        round_path = self.base / rid / "1"
        for name, array, ex in (
            ("review_result.json", "findings", findings_exit),
            ("evaluate_result.json", "evaluations", evaluations_exit),
        ):
            data = {array: []}
            if ex is not None:
                data["exit"] = ex
            (round_path / name).write_text(json.dumps(data), encoding="utf-8")

    def next_exists(self):
        return [rid for rid in self.ids if (self.base / rid / "2").exists()]

    def advance(self, rid=None, number="1"):
        return run(str(self.root), self.rid if rid is None else rid, number)

    def test_advances_all_units(self):
        code, payload = self.advance()
        self.assertEqual((code, payload), (0, {"round_number": 2}))
        self.assertEqual(self.next_exists(), self.ids)
        for rid in self.ids:
            self.assertEqual(list((self.base / rid / "2").iterdir()), [])

    def test_unsealed_unit_advances_nothing_and_lists_all_problems(self):
        self.seal("u2", findings_exit=None)
        self.seal("u3", evaluations_exit="1")
        code, payload = self.advance()
        self.assertEqual(code, 1)
        self.assertEqual(self.next_exists(), [])
        errors = payload["errors"]
        self.assertEqual(len(errors), 2)
        self.assertTrue(errors[0].startswith("unit_index=2 review_id=u2 findings:"))
        self.assertTrue(errors[1].startswith("unit_index=3 review_id=u3 evaluations:"))

    def test_missing_result_advances_nothing(self):
        (self.base / "u1" / "1" / "evaluate_result.json").unlink()
        code, payload = self.advance()
        self.assertEqual(code, 1)
        self.assertEqual(self.next_exists(), [])
        self.assertIn("unit_index=1 review_id=u1 evaluations:", payload["errors"][0])

    def test_existing_next_round_advances_nothing_and_is_kept(self):
        (self.base / "u2" / "2").mkdir()
        (self.base / "u2" / "2" / "keep.txt").write_text("x", encoding="utf-8")
        code, payload = self.advance()
        self.assertEqual(code, 1)
        self.assertEqual(self.next_exists(), ["u2"])
        self.assertTrue(
            any("unit_index=2 review_id=u2 next_round:" in e for e in payload["errors"])
        )
        self.assertEqual(
            (self.base / "u2" / "2" / "keep.txt").read_text(encoding="utf-8"), "x"
        )

    def _run_module(self, fake):
        module = load_module()
        out = io.StringIO()
        real = module._run_script
        with mock.patch.object(module, "_run_script", lambda *a: fake(real, *a)):
            with contextlib.redirect_stdout(out):
                code = module.run_cli([str(self.root), self.rid, "1"])
        return code, json.loads(out.getvalue())

    def test_midway_failure_removes_created_next_rounds(self):
        module = load_module()
        calls = []

        def fake(real, script, root, review_id, number):
            if script == module.ADVANCE_ROUND:
                calls.append(review_id)
                if review_id == "u3":
                    return 1, {"errors": ["失敗（テスト）"]}, ""
            return real(script, root, review_id, number)

        code, payload = self._run_module(fake)
        self.assertEqual(code, 1)
        self.assertEqual(calls, ["u1", "u2", "u3"])
        self.assertIn("失敗（テスト）", payload["errors"][0])
        self.assertEqual(self.next_exists(), [])

    def test_round_number_mismatch_fails_and_removes_created_next_rounds(self):
        module = load_module()

        def fake(real, script, root, review_id, number):
            code, payload, stderr = real(script, root, review_id, number)
            if script == module.ADVANCE_ROUND and review_id == "u2":
                payload = {"round_number": 9}
            return code, payload, stderr

        code, payload = self._run_module(fake)
        self.assertEqual(code, 1)
        self.assertIn("一致しません", payload["errors"][0])
        self.assertEqual(self.next_exists(), [])

    def test_cleanup_failure_is_reported(self):
        module = load_module()

        def fake(real, script, root, review_id, number):
            if script == module.ADVANCE_ROUND and review_id == "u2":
                return 1, {"errors": ["失敗（テスト）"]}, ""
            return real(script, root, review_id, number)

        def bad_rmdir(path):
            raise OSError("削除不可（テスト）")

        with mock.patch.object(Path, "rmdir", bad_rmdir):
            code, payload = self._run_module(fake)
        self.assertEqual(code, 1)
        self.assertTrue(
            any("削除できません" in e and "削除不可" in e for e in payload["errors"])
        )

    def test_rejects_invalid_roster_id_and_missing_or_broken_roster(self):
        for bad in ("a/b", "..", ""):
            with self.subTest(roster_id=bad):
                code, payload = self.advance(rid=bad)
                self.assertEqual(code, 1)
                self.assertIn("errors", payload)
        code, payload = self.advance(rid="nonexistent")
        self.assertEqual(code, 1)
        self.assertIn("errors", payload)
        (self.base / self.rid / "roster.json").write_text("{broken", encoding="utf-8")
        code, payload = self.advance()
        self.assertEqual(code, 1)
        self.assertIn("errors", payload)
        self.assertEqual(self.next_exists(), [])

    def test_non_integer_round_number_is_argument_error(self):
        code, _ = self.advance(number="x")
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
