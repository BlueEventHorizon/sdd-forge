#!/usr/bin/env python3
"""publish_units.py の契約テスト（DES-066 §3.15・§6）。

- 漏れ・余りがあるとき、依頼が 1 つも公開されず、errors に両方の一覧が並ぶ
- 全対象を覆うとき、全単位の依頼とラウンド 1 の置き場と roster.json が公開される
- 同じファイルが複数の単位の持ち分に入っても失敗しない
- 全単位の依頼の focus・scope の内容が同じ
- 公開の途中で失敗したとき、公開済みの単位が削除され、元の入力が残る
- 成功したときだけ元の入力が削除される
- 公開済み・下書きに単位が無い・対象を列挙できない・不正な roster_id は exit 1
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

SCRIPTS = REPO_ROOT / "plugins" / "forge" / "skills" / "review" / "scripts"
PUBLISH = SCRIPTS / "publish_units.py"
ADD = SCRIPTS / "add_unit.py"
BEGIN = SCRIPTS / "begin_units.py"


def run(script, *args):
    completed = subprocess.run(
        [sys.executable, str(script), *args], capture_output=True, text=True
    )
    payload = json.loads(completed.stdout) if completed.stdout.strip() else None
    return completed.returncode, payload


def load_module():
    spec = importlib.util.spec_from_file_location("publish_units_under_test", PUBLISH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class PublishUnitsTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.names = ["a.md", "b.md", "c.md"]
        self.files = []
        for name in self.names:
            f = self.root / name
            f.write_text("x", encoding="utf-8")
            self.files.append(str(f))
        _, payload = run(BEGIN, str(self.root))
        self.rid = payload["roster_id"]
        self.dir = self.root / ".temp" / "forge" / "review" / self.rid
        self.focus = self.root / "focus.txt"
        self.scope = self.root / "scope.txt"
        self.focus.write_text("重点 観点\n", encoding="utf-8")
        self.scope.write_text("到達目標\n", encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def add_unit(self, owned, reference_ids=None):
        args = [str(self.root), self.rid, "--owned", *owned]
        if reference_ids:
            args += ["--reference-ids", *reference_ids]
        code, _ = run(ADD, *args)
        self.assertEqual(code, 0)

    def publish_args(self, names=None, with_inputs=True, rid=None):
        names = self.names if names is None else names
        args = [
            str(self.root),
            rid if rid is not None else self.rid,
            "--mode",
            "files",
            "--files",
            ",".join(names),
        ]
        if with_inputs:
            args += ["--focus-file", str(self.focus), "--scope-file", str(self.scope)]
        return args

    def publish(self, **kwargs):
        return run(PUBLISH, *self.publish_args(**kwargs))

    def request_dirs(self):
        base = self.root / ".temp" / "forge" / "review"
        return sorted(p.name for p in base.iterdir() if p.name != self.rid)

    def request(self, review_id):
        path = self.root / ".temp" / "forge" / "review" / review_id
        return json.loads((path / "review_request.json").read_text(encoding="utf-8"))

    def test_missing_target_publishes_nothing(self):
        self.add_unit(self.files[:2])
        code, payload = self.publish()
        self.assertEqual(code, 1)
        self.assertTrue(any(self.files[2] in e for e in payload["errors"]))
        self.assertEqual(self.request_dirs(), [])
        self.assertFalse((self.dir / "roster.json").exists())
        self.assertTrue((self.dir / "roster_draft.json").exists())

    def test_extra_owned_publishes_nothing_and_lists_both(self):
        extra = self.root / "extra.md"
        extra.write_text("x", encoding="utf-8")
        self.add_unit([self.files[0], self.files[1], str(extra)])
        code, payload = self.publish(names=["a.md", "b.md", "c.md"])
        self.assertEqual(code, 1)
        joined = "\n".join(payload["errors"])
        self.assertIn(self.files[2], joined)
        self.assertIn(str(extra), joined)
        self.assertEqual(self.request_dirs(), [])

    def test_publishes_all_units_and_roster(self):
        self.add_unit([self.files[0]], ["dl-sec001"])
        self.add_unit([self.files[1], self.files[2]])
        code, payload = self.publish()
        self.assertEqual(code, 0)
        self.assertEqual(payload["round_number"], 1)
        units = payload["units"]
        self.assertEqual([u["unit_index"] for u in units], [1, 2])
        ids = [u["review_id"] for u in units]
        self.assertEqual(len(set(ids)), 2)
        base = self.root / ".temp" / "forge" / "review"
        for review_id in ids:
            self.assertTrue((base / review_id / "review_request.json").is_file())
            self.assertTrue((base / review_id / "1").is_dir())
        roster = json.loads((self.dir / "roster.json").read_text(encoding="utf-8"))
        self.assertEqual(
            roster,
            {
                "units": [
                    {"unit_index": 1, "review_id": ids[0], "owned": [self.files[0]]},
                    {
                        "unit_index": 2,
                        "review_id": ids[1],
                        "owned": [self.files[1], self.files[2]],
                    },
                ]
            },
        )
        self.assertFalse((self.dir / "roster_draft.json").exists())
        first = self.request(ids[0])
        self.assertEqual(first["targets"], [{"paths": [self.files[0]]}])
        self.assertEqual(first["reference_ids"], ["dl-sec001"])
        self.assertNotIn("references", first)
        self.assertEqual(set(self.request(ids[1])), {"targets", "focus", "scope"})

    def test_reference_ids_are_carried_into_each_request(self):
        self.add_unit([self.files[0]], ["dl-sec001", "DLID-doc0001"])
        self.add_unit([self.files[1], self.files[2]])
        code, payload = self.publish()
        self.assertEqual(code, 0)
        ids = [u["review_id"] for u in payload["units"]]
        first, second = self.request(ids[0]), self.request(ids[1])
        self.assertEqual(first["reference_ids"], ["dl-sec001", "DLID-doc0001"])
        self.assertNotIn("reference_ids", second)

    def test_overlapping_owned_is_allowed(self):
        self.add_unit([self.files[0], self.files[1]])
        self.add_unit([self.files[1], self.files[2]])
        code, payload = self.publish()
        self.assertEqual(code, 0)
        self.assertEqual(len(payload["units"]), 2)

    def test_all_units_carry_same_focus_and_scope(self):
        for f in self.files:
            self.add_unit([f])
        code, payload = self.publish()
        self.assertEqual(code, 0)
        for unit in payload["units"]:
            req = self.request(unit["review_id"])
            self.assertEqual(req["focus"], "重点 観点\n")
            self.assertEqual(req["scope"], "到達目標\n")

    def test_inputs_are_optional(self):
        for f in self.files:
            self.add_unit([f])
        code, payload = self.publish(with_inputs=False)
        self.assertEqual(code, 0)
        req = self.request(payload["units"][0]["review_id"])
        self.assertNotIn("focus", req)
        self.assertNotIn("scope", req)

    def test_inputs_deleted_only_on_success(self):
        for f in self.files:
            self.add_unit([f])
        code, _ = self.publish()
        self.assertEqual(code, 0)
        self.assertFalse(self.focus.exists())
        self.assertFalse(self.scope.exists())

    def test_inputs_kept_on_coverage_failure(self):
        self.add_unit(self.files[:1])
        code, _ = self.publish()
        self.assertEqual(code, 1)
        self.assertTrue(self.focus.exists())
        self.assertTrue(self.scope.exists())

    def test_midway_failure_deletes_published_units_and_keeps_inputs(self):
        module = load_module()
        for f in self.files:
            self.add_unit([f])
        real = module._publish_one
        calls = []

        def flaky(project_root, unit, focus_file, scope_file):
            calls.append(unit["unit_index"])
            if len(calls) == 3:
                return None, "公開に失敗しました（テスト）"
            return real(project_root, unit, focus_file, scope_file)

        out = io.StringIO()
        with mock.patch.object(module, "_publish_one", flaky):
            with contextlib.redirect_stdout(out):
                code = module.run_cli(self.publish_args())
        payload = json.loads(out.getvalue())
        self.assertEqual(code, 1)
        self.assertEqual(calls, [1, 2, 3])
        self.assertIn("公開に失敗しました（テスト）", payload["errors"][0])
        self.assertEqual(self.request_dirs(), [])
        self.assertFalse((self.dir / "roster.json").exists())
        self.assertTrue((self.dir / "roster_draft.json").exists())
        self.assertTrue(self.focus.exists())
        self.assertTrue(self.scope.exists())

    def test_real_publish_request_failure_cleans_up(self):
        # 存在しない --focus-file は publish_request.py を実際に失敗させる
        for f in self.files:
            self.add_unit([f])
        args = self.publish_args()
        args[args.index("--focus-file") + 1] = str(self.root / "nofocus.txt")
        code, payload = run(PUBLISH, *args)
        self.assertEqual(code, 1)
        self.assertIn("errors", payload)
        self.assertEqual(self.request_dirs(), [])
        self.assertTrue(self.scope.exists())
        self.assertTrue((self.dir / "roster_draft.json").exists())

    def test_rejects_published_roster(self):
        self.add_unit(self.files)
        (self.dir / "roster.json").write_text('{"units": []}', encoding="utf-8")
        code, payload = self.publish()
        self.assertEqual(code, 1)
        self.assertIn("errors", payload)
        self.assertEqual(self.request_dirs(), [])

    def test_rejects_draft_without_units(self):
        code, payload = self.publish()
        self.assertEqual(code, 1)
        self.assertIn("errors", payload)
        self.assertEqual(self.request_dirs(), [])
        self.assertTrue(self.focus.exists())

    def test_rejects_missing_draft(self):
        self.add_unit(self.files)
        (self.dir / "roster_draft.json").unlink()
        code, payload = self.publish()
        self.assertEqual(code, 1)
        self.assertIn("errors", payload)

    def test_rejects_unknown_or_invalid_roster_id(self):
        for bad in ("nonexistent", "a/b", "..", ""):
            with self.subTest(roster_id=bad):
                code, payload = self.publish(rid=bad)
                self.assertEqual(code, 1)
                self.assertIn("errors", payload)

    def test_target_enumeration_failure(self):
        self.add_unit(self.files)
        code, payload = self.publish(names=["a.md", "missing.md"])
        self.assertEqual(code, 1)
        self.assertIn("対象を列挙できません", payload["errors"][0])
        self.assertEqual(self.request_dirs(), [])
        self.assertTrue(self.focus.exists())

    def test_dirs_mode_covers_files_under_directory(self):
        sub = self.root / "sub"
        sub.mkdir()
        inner = sub / "x.md"
        inner.write_text("x", encoding="utf-8")
        subprocess.run(["git", "init", "-q"], cwd=str(self.root), check=True)
        self.add_unit([str(inner)])
        code, payload = run(
            PUBLISH,
            str(self.root),
            self.rid,
            "--mode",
            "dirs",
            "--dirs",
            "sub",
        )
        self.assertEqual(code, 0)
        self.assertEqual(len(payload["units"]), 1)

    def test_missing_mode_is_argument_error(self):
        code, _ = run(PUBLISH, str(self.root), self.rid)
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
