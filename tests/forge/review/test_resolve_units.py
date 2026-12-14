#!/usr/bin/env python3
"""resolve_units.py の契約テスト（DES-066 §3.15・§6）。

- 全単位の所見・評価が揃っているとき、単位ごとのパスと件数、actionable_total を返して exit 0
- 1 単位の所見が未完了のとき、残りを判定し、全失敗を errors に並べ、全単位を（読めた側だけ持たせて）units に添えて exit 1。
  actionable_total は返さない
- roster.json が無い・壊れているとき exit 1
- 既存 script が終了コード 1 以外で終えたとき、script の不具合として errors に書く
- 本文を標準出力に載せない
"""

import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from tests import REPO_ROOT

SCRIPTS = REPO_ROOT / "plugins" / "forge" / "skills" / "review" / "scripts"
RESOLVE = SCRIPTS / "resolve_units.py"

SECRET = "SECRET-BODY-TEXT"


def run(*args):
    completed = subprocess.run(
        [sys.executable, str(RESOLVE), *args], capture_output=True, text=True
    )
    payload = json.loads(completed.stdout) if completed.stdout.strip() else None
    return completed.returncode, payload, completed.stdout


def load_module():
    spec = importlib.util.spec_from_file_location("resolve_units_under_test", RESOLVE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ResolveUnitsTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name).resolve()
        self.base = self.root / ".temp" / "forge" / "review"
        self.rid = "roster-1"
        self.rdir = self.base / self.rid
        self.rdir.mkdir(parents=True)
        self.review_ids = ["rev-a", "rev-b", "rev-c"]
        self.round = 1

    def write_roster(self, ids=None):
        ids = self.review_ids if ids is None else ids
        units = [
            {"unit_index": i + 1, "review_id": rid, "owned": ["/x"]}
            for i, rid in enumerate(ids)
        ]
        (self.rdir / "roster.json").write_text(
            json.dumps({"units": units}), encoding="utf-8"
        )

    def write_result(self, review_id, name, payload):
        d = self.base / review_id / str(self.round)
        d.mkdir(parents=True, exist_ok=True)
        (d / name).write_text(json.dumps(payload), encoding="utf-8")

    def complete(self, review_id, dispositions):
        self.write_result(
            review_id,
            "review_result.json",
            {"findings": [{"id": "F1", "body": SECRET}], "exit": "0"},
        )
        self.write_result(
            review_id,
            "evaluate_result.json",
            {
                "evaluations": [
                    {"finding_id": f"F{i}", "disposition": d, "body": SECRET}
                    for i, d in enumerate(dispositions)
                ],
                "exit": "0",
            },
        )

    def resolve(self, rid=None):
        return run(str(self.root), rid or self.rid, str(self.round))

    def complete_all(self):
        self.write_roster()
        self.complete("rev-a", ["valid", "invalid"])
        self.complete("rev-b", ["flawed_premise", "valid", "out_of_scope"])
        self.complete("rev-c", [])

    def test_all_complete_returns_paths_counts_and_total(self):
        self.complete_all()
        code, payload, _ = self.resolve()
        self.assertEqual(code, 0)
        self.assertEqual(payload["roster"], str(self.rdir / "roster.json"))
        self.assertEqual(
            [
                (u["unit_index"], u["review_id"], u["actionable"])
                for u in payload["units"]
            ],
            [(1, "rev-a", 1), (2, "rev-b", 2), (3, "rev-c", 0)],
        )
        for unit in payload["units"]:
            d = self.base / unit["review_id"] / "1"
            self.assertEqual(unit["findings"], str(d / "review_result.json"))
            self.assertEqual(unit["evaluations"], str(d / "evaluate_result.json"))
        self.assertEqual(payload["actionable_total"], 3)
        self.assertNotIn("errors", payload)

    def test_does_not_print_bodies(self):
        self.complete_all()
        _, _, stdout = self.resolve()
        self.assertNotIn(SECRET, stdout)

    def test_unfinished_findings_collects_failures_and_keeps_good_units(self):
        self.complete_all()
        (self.base / "rev-b" / "1" / "review_result.json").unlink()
        code, payload, stdout = self.resolve()
        self.assertEqual(code, 1)
        self.assertNotIn("actionable_total", payload)
        self.assertEqual(
            [u["review_id"] for u in payload["units"]], ["rev-a", "rev-b", "rev-c"]
        )
        by_id = {u["review_id"]: u for u in payload["units"]}
        self.assertNotIn("findings", by_id["rev-b"])
        self.assertIn("evaluations", by_id["rev-b"])
        # 所見が無い単位 rev-b: findings の失敗だけ（評価・件数は読める）
        joined = "\n".join(payload["errors"])
        self.assertIn("unit_index=2 review_id=rev-b findings:", joined)
        self.assertNotIn("review_id=rev-a", joined)
        self.assertNotIn("review_id=rev-c", joined)
        self.assertNotIn(SECRET, stdout)

    def test_evaluator_failure_keeps_findings_path_of_that_unit(self):
        # 評価だけが失敗した単位は、評価を経ていない未評価の所見として載せるため、所見のパスを残す
        self.complete_all()
        (self.base / "rev-b" / "1" / "evaluate_result.json").unlink()
        code, payload, _ = self.resolve()
        self.assertEqual(code, 1)
        self.assertNotIn("actionable_total", payload)
        unit = {u["review_id"]: u for u in payload["units"]}["rev-b"]
        self.assertEqual(
            unit["findings"], str(self.base / "rev-b" / "1" / "review_result.json")
        )
        self.assertNotIn("evaluations", unit)

    def test_unavailable_evaluation_does_not_assert_agent_has_stopped(self):
        self.complete_all()
        evaluation = self.base / "rev-b" / "1" / "evaluate_result.json"
        evaluation.unlink()
        for state, expected in (
            ("missing", "評価の結果がありません"),
            ("unsealed", "評価の結果が封緘されていません"),
        ):
            with self.subTest(state=state):
                if state == "unsealed":
                    self.write_result("rev-b", evaluation.name, {"evaluations": []})
                code, payload, _ = self.resolve()
                self.assertEqual(code, 1)
                self.assertNotIn("actionable_total", payload)
                self.assertEqual(
                    payload["errors"],
                    [
                        f"unit_index=2 review_id=rev-b {side}: {expected}: round_number=1"
                        for side in ("evaluations", "actionable")
                    ],
                )
        self.complete("rev-b", ["valid"])
        code, payload, _ = self.resolve()
        self.assertEqual(code, 0)
        self.assertEqual(payload["actionable_total"], 2)

    def test_lists_failures_of_every_unit(self):
        self.write_roster()
        self.complete("rev-a", ["valid"])
        # rev-b・rev-c は結果が全く無い
        code, payload, _ = self.resolve()
        self.assertEqual(code, 1)
        self.assertNotIn("actionable_total", payload)
        self.assertEqual(
            [u["review_id"] for u in payload["units"]], ["rev-a", "rev-b", "rev-c"]
        )
        for unit in payload["units"][1:]:
            self.assertEqual(set(unit), {"unit_index", "review_id"})
        errors = payload["errors"]
        for index, rid in ((2, "rev-b"), (3, "rev-c")):
            for side in ("findings", "evaluations", "actionable"):
                self.assertTrue(
                    any(
                        e.startswith(f"unit_index={index} review_id={rid} {side}: ")
                        for e in errors
                    ),
                    (rid, side),
                )
        self.assertEqual(len(errors), 6)

    def test_missing_roster_fails(self):
        code, payload, _ = self.resolve()
        self.assertEqual(code, 1)
        self.assertEqual(list(payload), ["errors"])

    def test_broken_roster_fails(self):
        (self.rdir / "roster.json").write_text("{broken", encoding="utf-8")
        code, payload, _ = self.resolve()
        self.assertEqual(code, 1)
        self.assertEqual(list(payload), ["errors"])

    def test_invalid_roster_id_fails(self):
        for bad in ("..", "a/b"):
            code, payload, _ = self.resolve(rid=bad)
            self.assertEqual(code, 1, bad)
            self.assertIn("errors", payload)

    def test_unexpected_exit_code_is_reported_as_script_defect(self):
        self.complete_all()
        module = load_module()
        real = module._call_script

        def fake(script, *argv):
            if script.name == "count_actionable.py" and argv[1] == "rev-b":
                return 2, None
            return real(script, *argv)

        buf = io.StringIO()
        with mock.patch.object(module, "_call_script", fake), redirect_stdout(buf):
            code = module.run_cli([str(self.root), self.rid, "1"])
        payload = json.loads(buf.getvalue())
        self.assertEqual(code, 1)
        self.assertNotIn("actionable_total", payload)
        self.assertEqual(
            [u["review_id"] for u in payload["units"]], ["rev-a", "rev-b", "rev-c"]
        )
        self.assertNotIn("actionable", payload["units"][1])
        self.assertEqual(len(payload["errors"]), 1)
        error = payload["errors"][0]
        self.assertIn("unit_index=2 review_id=rev-b actionable:", error)
        self.assertIn("script の不具合", error)
        self.assertIn("exit=2", error)


if __name__ == "__main__":
    unittest.main()
