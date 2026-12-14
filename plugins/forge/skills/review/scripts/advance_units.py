#!/usr/bin/env python3
"""単位の一覧に載った全単位のラウンドを、全か無かで進める（DES-066 §3.15 M-30）。

次の順に行う。

1. 先に、全単位について ``body_resolve_findings.py``・``body_resolve_evaluations.py`` を呼び、
   所見・評価が正常に封緘されていることと、次のラウンドの置き場が存在しないことを確かめる。
   問題が 1 つでもあれば、問題を全部 ``errors`` に並べ、何も作らずに失敗する。
2. 全単位について既存の ``advance_round.py`` を呼ぶ。1 つが失敗したら、この呼び出しで作った
   次のラウンドの置き場（空のディレクトリ）を削除して失敗する。
3. 返る ``round_number`` が全単位で同じでなければ、手順 2 と同じ後始末をして失敗する。

後始末は、この呼び出しで成功を確認できた単位の次のラウンドの置き場だけを ``rmdir`` で行う
（再帰削除はしない。既存の置き場は手順 1 で不在を確かめているので消さない）。

``roster_id`` が不正、または ``roster.json`` が無い・読めないときは、何も作らずに失敗する。

## 終了コード

| code | 意味                                                                                  |
| ---- | ------------------------------------------------------------------------------------- |
| 0    | 全単位を進めた（標準出力は ``{"round_number": <次の値>}``）                           |
| 1    | 区別のないエラー（標準出力の ``errors`` に理由。何も進めない、または作った分を削除） |
| 2    | 引数を受理できない（``argparse``）                                                    |

Usage:
    python3 advance_units.py PROJECT_ROOT ROSTER_ID ROUND_NUMBER
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import roster_store  # noqa: E402

review_common = roster_store.review_common

SCRIPTS_DIR = Path(__file__).resolve().parents[3] / "scripts" / "review"
RESOLVE_FINDINGS = SCRIPTS_DIR / "body_resolve_findings.py"
RESOLVE_EVALUATIONS = SCRIPTS_DIR / "body_resolve_evaluations.py"
ADVANCE_ROUND = SCRIPTS_DIR / "advance_round.py"


def _run_script(script, project_root, review_id, round_number):
    """既存の script をサブプロセスで呼ぶ。``(終了コード, 標準出力の JSON または None, 標準エラー)`` を返す。"""
    completed = subprocess.run(
        [
            sys.executable,
            str(script),
            str(project_root),
            review_id,
            str(round_number),
        ],
        capture_output=True,
        text=True,
    )
    try:
        payload = json.loads(completed.stdout)
    except ValueError:
        payload = None
    return completed.returncode, payload, completed.stderr.strip()


def _failure_detail(script, code, payload, stderr):
    """失敗した既存 script の理由（自然文）を返す。"""
    if (
        code == 1
        and isinstance(payload, dict)
        and isinstance(payload.get("errors"), list)
    ):
        return " / ".join(str(r) for r in payload["errors"])
    return (
        f"{script.name} が想定外の結果で終了した（script の不具合）: exit {code}: "
        f"{stderr or json.dumps(payload, ensure_ascii=False)}"
    )


def _units(roster):
    """一覧から ``(unit_index, review_id)`` を順に返す。形が不正なら ``ValueError``。"""
    units = []
    for position, unit in enumerate(roster["units"], start=1):
        review_id = unit.get("review_id") if isinstance(unit, dict) else None
        if not isinstance(review_id, str) or not review_id:
            raise ValueError(f"review_id を持たない単位があります: {unit!r}")
        index = unit.get("unit_index", position)
        units.append((index, review_id))
    return units


def _precheck(project_root, units, round_number):
    """全単位の所見・評価の封緘と次の置き場の不在を確かめる。問題を全部返す。"""
    problems = []
    next_number = round_number + 1
    for unit_index, review_id in units:
        prefix = f"unit_index={unit_index} review_id={review_id}"
        for label, script in (
            ("findings", RESOLVE_FINDINGS),
            ("evaluations", RESOLVE_EVALUATIONS),
        ):
            code, payload, stderr = _run_script(
                script, project_root, review_id, round_number
            )
            if code != 0:
                problems.append(
                    f"{prefix} {label}: {_failure_detail(script, code, payload, stderr)}"
                )
        if review_common.round_dir(project_root, review_id, next_number).exists():
            problems.append(
                f"{prefix} next_round: 次のラウンドの置き場が既にあります: round_number={next_number}"
            )
    return problems


def _cleanup(project_root, created, next_number):
    """この呼び出しで作った次のラウンドの置き場を ``rmdir`` で削除する。削除できない理由を返す。"""
    errors = []
    for unit_index, review_id in created:
        path = review_common.round_dir(project_root, review_id, next_number)
        try:
            path.rmdir()
        except OSError as exc:
            errors.append(
                f"unit_index={unit_index} review_id={review_id} next_round: "
                f"作った置き場を削除できません: {path}: {exc}"
            )
    return errors


def cmd_advance(args):
    reason = roster_store.invalid_roster_id(args.roster_id)
    if reason:
        return review_common.error(reason)
    roster_file = roster_store.roster_path(args.project_root, args.roster_id)
    try:
        units = _units(roster_store.read_json(roster_file))
    except (OSError, ValueError) as exc:
        return review_common.error(f"単位の一覧を読めません: {exc}")
    if not units:
        return review_common.error("単位の一覧に単位がありません")

    problems = _precheck(args.project_root, units, args.round_number)
    if problems:
        return review_common.error(*problems)

    next_number = args.round_number + 1
    created = []
    returned = []
    for unit_index, review_id in units:
        code, payload, stderr = _run_script(
            ADVANCE_ROUND, args.project_root, review_id, args.round_number
        )
        if code != 0:
            errors = [
                f"unit_index={unit_index} review_id={review_id} next_round: "
                f"{_failure_detail(ADVANCE_ROUND, code, payload, stderr)}"
            ]
            errors += _cleanup(args.project_root, created, next_number)
            return review_common.error(*errors)
        created.append((unit_index, review_id))
        number = payload.get("round_number") if isinstance(payload, dict) else None
        returned.append((unit_index, review_id, number))

    numbers = {number for _, _, number in returned}
    if numbers != {next_number}:
        detail = ", ".join(
            f"unit_index={i} review_id={r} round_number={n!r}" for i, r, n in returned
        )
        errors = [
            f"単位の間で次の round_number が一致しません（期待値 {next_number}）: {detail}"
        ]
        errors += _cleanup(args.project_root, created, next_number)
        return review_common.error(*errors)

    review_common.emit({"round_number": next_number})
    return 0


def build_parser():
    parser = argparse.ArgumentParser()
    parser.add_argument("project_root")
    parser.add_argument("roster_id")
    parser.add_argument("round_number", type=int)
    return parser


def run_cli(argv=None):
    return cmd_advance(build_parser().parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(run_cli())
