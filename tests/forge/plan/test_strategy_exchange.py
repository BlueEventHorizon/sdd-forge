#!/usr/bin/env python3
"""strategy_exchange.py の契約テスト。

start-plan と plan-strategist の受け渡しが、識別値（出力先ディレクトリと feature 名）だけで
成立すること、成否が終了の値で判定されること、片付けが成否にかかわらず行われることを検証する。
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


from tests import REPO_ROOT

SCRIPT = REPO_ROOT / "plugins" / "forge" / "scripts" / "plan" / "strategy_exchange.py"


def run(*args, cwd=None):
    completed = subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        cwd=cwd,
    )
    payload = json.loads(completed.stdout) if completed.stdout.strip() else None
    return completed.returncode, payload


class StrategyExchangeTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.plan_dir = self.root / "specs" / "foo" / "plan"
        self.req = self.root / "specs" / "foo" / "requirements" / "REQ-001_foo_spec.md"
        self.des = self.root / "specs" / "foo" / "design" / "DES-001_foo_design.md"
        for p in (self.req, self.des):
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("# doc\n", encoding="utf-8")
        self.identity = ["--output-dir", str(self.plan_dir), "--feature", "foo"]

    def tearDown(self):
        self._tmp.cleanup()

    def _open(self, *extra):
        return run(
            "open",
            *self.identity,
            "--requirement-doc",
            str(self.req),
            "--design-doc",
            str(self.des),
            *extra,
        )

    def _request(self):
        return json.loads(
            (self.plan_dir / "foo_strategy_request.json").read_text(encoding="utf-8")
        )

    def _survey(self, *docs, reverse_lookup=True, state="読んだ"):
        """「調査した範囲」節を持つ戦略書の本文を作る（docs は記録する文書のパス）。"""
        rows = "".join(f"| {Path(d).name} | {state} |\n" for d in docs)
        if reverse_lookup:
            rows += "| 逆引き: foo（plugins/） | 該当なし |\n"
        return f"# foo 実装戦略\n\n## 調査した範囲\n\n| 対象 | 状態 |\n| --- | --- |\n{rows}\n## アプローチ\n"

    def _write_strategy(self, text=None):
        if text is None:
            text = self._survey(self.req, self.des)
        (self.plan_dir / "foo_strategy.md").write_text(text, encoding="utf-8")

    # --- open ---------------------------------------------------------------

    def test_open_creates_plan_dir_and_publishes_request(self):
        code, payload = self._open()
        self.assertEqual(code, 0)
        self.assertEqual(payload, {"status": "ok"})
        request = self._request()
        self.assertEqual(request["feature"], "foo")
        self.assertEqual(request["requirement_docs"], [str(self.req.resolve())])
        self.assertEqual(request["design_docs"], [str(self.des.resolve())])
        self.assertEqual(request["rules_docs"], [])
        self.assertEqual(request["related_spec_docs"], [])
        self.assertIsNone(request["existing_strategy"])
        self.assertEqual(
            request["strategy_path"], str((self.plan_dir / "foo_strategy.md").resolve())
        )

    def test_open_stdout_does_not_carry_request_body(self):
        """依頼の中身を標準出力に載せない（運ぶのは識別値だけ）。"""
        _, payload = self._open()
        self.assertNotIn("requirement_docs", payload)
        self.assertNotIn("path", payload)

    def test_open_keeps_order_of_multiple_docs(self):
        other = self.des.parent / "DES-002_bar_design.md"
        other.write_text("# bar\n", encoding="utf-8")
        run(
            "open",
            *self.identity,
            "--requirement-doc",
            str(self.req),
            "--design-doc",
            str(other),
            "--design-doc",
            str(self.des),
        )
        self.assertEqual(
            self._request()["design_docs"],
            [str(other.resolve()), str(self.des.resolve())],
        )

    def test_open_publishes_related_spec_docs_in_order(self):
        """関連する既存の仕様書は、呼び出し元が検索して渡した順のまま依頼に載る。"""
        old = self.root / "specs" / "bar" / "design" / "DES-009_bar_design.md"
        old.parent.mkdir(parents=True, exist_ok=True)
        old.write_text("# bar\n", encoding="utf-8")
        code, _ = self._open(
            "--related-spec-doc", str(old), "--related-spec-doc", str(self.req)
        )
        self.assertEqual(code, 0)
        self.assertEqual(
            self._request()["related_spec_docs"],
            [str(old.resolve()), str(self.req.resolve())],
        )

    def test_open_converts_relative_paths_to_absolute(self):
        rel_req = self.req.relative_to(self.root)
        rel_des = self.des.relative_to(self.root)
        run(
            "open",
            "--output-dir",
            str(self.plan_dir.relative_to(self.root)),
            "--feature",
            "foo",
            "--requirement-doc",
            str(rel_req),
            "--design-doc",
            str(rel_des),
            cwd=str(self.root),
        )
        request = self._request()
        self.assertEqual(request["requirement_docs"], [str(self.req.resolve())])
        self.assertTrue(Path(request["strategy_path"]).is_absolute())

    def test_open_reports_existing_strategy(self):
        self.plan_dir.mkdir(parents=True)
        self._write_strategy("# 設計フェーズで書いた戦略\n")
        self._open()
        self.assertEqual(
            self._request()["existing_strategy"],
            str((self.plan_dir / "foo_strategy.md").resolve()),
        )

    def test_open_removes_stale_result(self):
        """前回の終了の値が残っていても、今回の策定を成功と誤判定しない。"""
        self.plan_dir.mkdir(parents=True)
        (self.plan_dir / "foo_strategy_result.json").write_text(
            '{"exit": "0"}', encoding="utf-8"
        )
        self._open()
        self.assertFalse((self.plan_dir / "foo_strategy_result.json").exists())

    def test_open_preserves_non_ascii_values(self):
        req = self.req.parent / "REQ-002_検索履歴_spec.md"
        req.write_text("# 検索履歴\n", encoding="utf-8")
        run(
            "open",
            "--output-dir",
            str(self.plan_dir),
            "--feature",
            "検索",
            "--requirement-doc",
            str(req),
            "--design-doc",
            str(self.des),
        )
        request = json.loads(
            (self.plan_dir / "検索_strategy_request.json").read_text(encoding="utf-8")
        )
        self.assertEqual(request["feature"], "検索")
        self.assertEqual(request["requirement_docs"], [str(req.resolve())])

    def test_open_requires_design_doc(self):
        """設計書は戦略の前提であり必須。欠けると引数エラーになる。"""
        completed = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "open",
                *self.identity,
                "--requirement-doc",
                str(self.req),
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(completed.returncode, 2)

    def test_open_accepts_missing_requirement_docs(self):
        """要件定義書を持たないプロジェクトがあるため、要件定義書は任意。"""
        code, _ = run("open", *self.identity, "--design-doc", str(self.des))
        self.assertEqual(code, 0)
        self.assertEqual(self._request()["requirement_docs"], [])

    def test_open_reports_write_failure_as_errors(self):
        """置き場を作れないとき、traceback ではなく errors で理由を返す。"""
        blocker = self.root / "blocker"
        blocker.write_text("", encoding="utf-8")
        code, payload = run(
            "open",
            "--output-dir",
            str(blocker / "plan"),
            "--feature",
            "foo",
            "--design-doc",
            str(self.des),
        )
        self.assertEqual(code, 1)
        self.assertEqual(payload["status"], "error")
        self.assertIsInstance(payload["errors"], list)

    # --- request-path -------------------------------------------------------

    def test_request_path_before_open_fails(self):
        code, payload = run("request-path", *self.identity)
        self.assertEqual(code, 1)
        self.assertEqual(payload["status"], "error")
        self.assertNotIn("path", payload)

    def test_error_carries_errors_as_array(self):
        """エラーの理由は常に配列で返す（1 件でも配列）。"""
        _, payload = run("request-path", *self.identity)
        self.assertIsInstance(payload["errors"], list)
        self.assertEqual(len(payload["errors"]), 1)
        self.assertNotIn("message", payload)

    def test_request_path_returns_absolute_path_only(self):
        self._open()
        code, payload = run("request-path", *self.identity)
        self.assertEqual(code, 0)
        self.assertEqual(set(payload), {"status", "path"})
        self.assertEqual(
            payload["path"],
            str((self.plan_dir / "foo_strategy_request.json").resolve()),
        )

    # --- finish -------------------------------------------------------------

    def test_finish_without_strategy_records_nothing(self):
        self._open()
        code, _ = run("finish", *self.identity)
        self.assertEqual(code, 1)
        self.assertFalse((self.plan_dir / "foo_strategy_result.json").exists())

    def test_finish_with_empty_strategy_records_nothing(self):
        self._open()
        self._write_strategy("")
        code, _ = run("finish", *self.identity)
        self.assertEqual(code, 1)
        self.assertFalse((self.plan_dir / "foo_strategy_result.json").exists())

    def test_finish_records_exit_zero(self):
        self._open()
        self._write_strategy()
        code, _ = run("finish", *self.identity)
        self.assertEqual(code, 0)
        result = json.loads(
            (self.plan_dir / "foo_strategy_result.json").read_text(encoding="utf-8")
        )
        self.assertEqual(result, {"exit": "0"})

    def _finish_fails_without_recording(self):
        code, payload = run("finish", *self.identity)
        self.assertEqual(code, 1)
        self.assertEqual(payload["status"], "error")
        self.assertFalse((self.plan_dir / "foo_strategy_result.json").exists())
        return payload

    def test_finish_without_survey_section_records_nothing(self):
        """調査した範囲を残していない戦略書は、読んだのか読み飛ばしたのか区別できない。"""
        self._open()
        self._write_strategy("# foo 実装戦略\n")
        payload = self._finish_fails_without_recording()
        self.assertIn("調査した範囲", payload["errors"][0])

    def test_finish_requires_every_related_spec_doc_in_survey(self):
        """依頼の関連する既存の仕様書が 1 件でも記録に無ければ、終了の値を記録しない。"""
        old = self.root / "specs" / "bar" / "design" / "DES-009_bar_design.md"
        old.parent.mkdir(parents=True, exist_ok=True)
        old.write_text("# bar\n", encoding="utf-8")
        self._open("--related-spec-doc", str(old))
        self._write_strategy()
        payload = self._finish_fails_without_recording()
        self.assertTrue(any(str(old.resolve()) in e for e in payload["errors"]))

    def test_finish_requires_every_rules_doc_in_survey(self):
        rule = self.root / "rules" / "foo_rule.md"
        rule.parent.mkdir(parents=True, exist_ok=True)
        rule.write_text("# rule\n", encoding="utf-8")
        self._open("--rules-doc", str(rule))
        self._write_strategy()
        payload = self._finish_fails_without_recording()
        self.assertTrue(any(str(rule.resolve()) in e for e in payload["errors"]))

    def test_finish_requires_state_on_each_survey_row(self):
        """文書名があるだけで状態（読んだ / 読めなかった）が無い行は、記録とみなさない。"""
        self._open()
        self._write_strategy(self._survey(self.req, self.des, state="あとで"))
        self._finish_fails_without_recording()

    def test_finish_requires_reverse_lookup_record(self):
        """逆引きは、該当なしも記録させる。無いと、探したのか探さなかったのか区別できない。"""
        self._open()
        self._write_strategy(self._survey(self.req, self.des, reverse_lookup=False))
        payload = self._finish_fails_without_recording()
        self.assertIn("逆引き", payload["errors"][0])

    def test_finish_accepts_unreadable_doc_when_recorded(self):
        """読めなかった文書は、読めなかったと記録すれば通る（読んだことにはしない）。"""
        self._open()
        self._write_strategy(self._survey(self.req, self.des, state="読めなかった"))
        code, _ = run("finish", *self.identity)
        self.assertEqual(code, 0)

    def test_finish_succeeds_after_survey_is_completed(self):
        """失敗しても何も記録されないので、節を直して呼び直せる。"""
        old = self.root / "specs" / "bar" / "design" / "DES-009_bar_design.md"
        old.parent.mkdir(parents=True, exist_ok=True)
        old.write_text("# bar\n", encoding="utf-8")
        self._open("--related-spec-doc", str(old))
        self._write_strategy()
        self._finish_fails_without_recording()
        self._write_strategy(self._survey(self.req, self.des, old))
        code, _ = run("finish", *self.identity)
        self.assertEqual(code, 0)

    def test_finish_ignores_survey_text_outside_the_section(self):
        """節の外に文書名があっても、記録とみなさない。"""
        self._open()
        text = (
            "# foo 実装戦略\n\n## 調査した範囲\n\n| 逆引き | 該当なし |\n\n"
            f"## 本文\n\n{self.req.name} 読んだ {self.des.name} 読んだ\n"
        )
        self._write_strategy(text)
        self._finish_fails_without_recording()

    def test_finish_does_not_overwrite(self):
        self._open()
        self._write_strategy()
        run("finish", *self.identity)
        code, _ = run("finish", *self.identity)
        self.assertEqual(code, 1)

    def test_finish_reports_write_failure_as_errors(self):
        """終了の値を書けないとき、traceback ではなく errors で理由を返す。"""
        self._open()
        self._write_strategy()
        self.plan_dir.chmod(0o500)
        try:
            code, payload = run("finish", *self.identity)
        finally:
            self.plan_dir.chmod(0o700)
        self.assertEqual(code, 1)
        self.assertEqual(payload["status"], "error")
        self.assertIsInstance(payload["errors"], list)

    # --- check --------------------------------------------------------------

    def test_check_success_cleans_up_and_keeps_strategy(self):
        self._open()
        self._write_strategy()
        run("finish", *self.identity)
        code, payload = run("check", *self.identity)
        self.assertEqual(code, 0)
        self.assertEqual(
            payload["strategy_path"], str((self.plan_dir / "foo_strategy.md").resolve())
        )
        self.assertFalse((self.plan_dir / "foo_strategy_request.json").exists())
        self.assertFalse((self.plan_dir / "foo_strategy_result.json").exists())
        self.assertTrue((self.plan_dir / "foo_strategy.md").exists())

    def test_check_without_exit_value_fails_and_cleans_up(self):
        """終了の値が取れない（落ちた・書き忘れた）ことを異常として扱う。"""
        self._open()
        self._write_strategy()
        code, payload = run("check", *self.identity)
        self.assertEqual(code, 1)
        self.assertEqual(payload["status"], "error")
        self.assertNotIn("strategy_path", payload)
        self.assertFalse((self.plan_dir / "foo_strategy_request.json").exists())

    def test_check_with_unknown_exit_value_fails(self):
        """定義に無い値は正常として通さない。"""
        self._open()
        (self.plan_dir / "foo_strategy_result.json").write_text(
            '{"exit": "1"}', encoding="utf-8"
        )
        code, _ = run("check", *self.identity)
        self.assertEqual(code, 1)

    def test_check_with_broken_result_fails(self):
        self._open()
        (self.plan_dir / "foo_strategy_result.json").write_text(
            "not json", encoding="utf-8"
        )
        code, _ = run("check", *self.identity)
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
