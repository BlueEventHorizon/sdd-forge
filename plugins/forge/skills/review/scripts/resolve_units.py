#!/usr/bin/env python3
"""単位の一覧の全単位について、所見・評価の結果を読み出せるかを判定し、パスと件数を返す（DES-066 §3.15 M-20・M-21）。

呼び出し元が全単位の完了を確認してから呼ぶ。この script は agent の実行状態を判定しない。

``roster.json`` の各単位（``unit_index`` の昇順）について、既存の ``body_resolve_findings.py``・
``body_resolve_evaluations.py``・``count_actionable.py`` を ``<project_root> <review_id> <round_number>``
で呼ぶ。1 つの単位・1 つの側が失敗しても残りを続けて判定し、失敗を全部集める。全単位を ``units``
に載せ、失敗した単位は読めた側（所見のパス等）だけを持つ。何も書かない。所見・評価の本文は標準出力に載せず、
パスと件数だけを返す。

失敗した側は ``errors`` に ``unit_index=n review_id=<id> <findings|evaluations|actionable>: <理由>``
で並べる。既存 script の終了コードが 1 以外（2 を含む）のときは、script の不具合として、その旨を書く。
1 つでも失敗があれば、標準出力は ``{"errors": [...], "units": [...]}``（``units`` は全単位。失敗した側のキーは持たない）で、
``actionable_total`` は返さない（一部の合計を全体の合計に見せない）。

標準出力（成功）は ``{"roster": "<roster.json の絶対パス>", "units": [{"unit_index": n,
"review_id": "<id>", "findings": "<パス>", "evaluations": "<パス>", "actionable": n}, ...],
"actionable_total": n}`` である。

## 終了コード

| code | 意味                                                                                       |
| ---- | ------------------------------------------------------------------------------------------ |
| 0    | 全単位の所見・評価を読み出せた                                                             |
| 1    | 区別のないエラー（標準出力の ``errors`` に理由。一覧が無い・壊れている、読めない単位がある） |
| 2    | 引数を受理できない（``argparse``）                                                         |

Usage:
    python3 resolve_units.py PROJECT_ROOT ROSTER_ID ROUND_NUMBER
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import roster_store  # noqa: E402

review_common = roster_store.review_common

SHARED_SCRIPTS = Path(__file__).resolve().parents[3] / "scripts" / "review"
BODY_RESOLVE_FINDINGS = SHARED_SCRIPTS / "body_resolve_findings.py"
BODY_RESOLVE_EVALUATIONS = SHARED_SCRIPTS / "body_resolve_evaluations.py"
COUNT_ACTIONABLE = SHARED_SCRIPTS / "count_actionable.py"


def _call_script(script, *argv):
    """共通 script をサブプロセスで呼ぶ。``(終了コード, 標準出力の JSON か None)`` を返す。"""
    completed = subprocess.run(
        [sys.executable, str(script), *argv], capture_output=True, text=True
    )
    payload = None
    if completed.stdout.strip():
        try:
            payload = json.loads(completed.stdout)
        except ValueError:
            payload = None
    return completed.returncode, payload


def _failure_reason(script_name, code, payload):
    """共通 script の失敗を、理由の文にする。1 以外の終了コードは script の不具合として書く。"""
    if (
        code == 1
        and isinstance(payload, dict)
        and isinstance(payload.get("errors"), list)
    ):
        return " / ".join(str(e) for e in payload["errors"])
    if code == 1:
        return f"{script_name} が失敗しました（errors を返していません）"
    return f"{script_name} が想定外の終了コードで終えました（script の不具合）: exit={code}"


def _units_in_order(roster):
    """一覧から ``(unit_index, review_id)`` を ``unit_index`` の昇順で返す。形が不正なら ``ValueError``。"""
    units = []
    for unit in roster["units"]:
        index = unit.get("unit_index") if isinstance(unit, dict) else None
        review_id = unit.get("review_id") if isinstance(unit, dict) else None
        if (
            not isinstance(index, int)
            or isinstance(index, bool)
            or not isinstance(review_id, str)
            or not review_id
        ):
            raise ValueError(
                f"unit_index・review_id を持たない単位があります: {unit!r}"
            )
        units.append((index, review_id))
    return sorted(units)


def _path_of(payload):
    path = payload.get("path") if isinstance(payload, dict) else None
    return path if isinstance(path, str) and path else None


def _resolve_unit(project_root, index, review_id, round_number):
    """単位 1 つの 3 つの側を判定する。``(読めた側だけを持つ単位の dict, 失敗の理由の配列)`` を返す。"""
    prefix = f"unit_index={index} review_id={review_id}"
    argv = (str(project_root), review_id, str(round_number))
    errors = []
    unit = {"unit_index": index, "review_id": review_id}

    for side, script in (
        ("findings", BODY_RESOLVE_FINDINGS),
        ("evaluations", BODY_RESOLVE_EVALUATIONS),
    ):
        code, payload = _call_script(script, *argv)
        if code != 0:
            errors.append(
                f"{prefix} {side}: " + _failure_reason(script.name, code, payload)
            )
        elif _path_of(payload) is None:
            errors.append(f"{prefix} {side}: {script.name} が path を返しませんでした")
        else:
            unit[side] = _path_of(payload)

    code, payload = _call_script(COUNT_ACTIONABLE, *argv)
    if code != 0:
        errors.append(
            f"{prefix} actionable: "
            + _failure_reason(COUNT_ACTIONABLE.name, code, payload)
        )
    else:
        count = payload.get("actionable") if isinstance(payload, dict) else None
        if not isinstance(count, int) or isinstance(count, bool):
            errors.append(
                f"{prefix} actionable: {COUNT_ACTIONABLE.name} が actionable を返しませんでした"
            )
        else:
            unit["actionable"] = count

    return unit, errors


def cmd_resolve(args):
    reason = roster_store.invalid_roster_id(args.roster_id)
    if reason:
        return review_common.error(reason)
    roster_file = roster_store.roster_path(args.project_root, args.roster_id)
    if not roster_file.is_file():
        return review_common.error(
            f"単位の一覧が公開されていません: roster_id={args.roster_id}"
        )
    try:
        units = _units_in_order(roster_store.read_json(roster_file))
    except (OSError, ValueError) as exc:
        return review_common.error(f"単位の一覧を読めません: {exc}")

    resolved = []
    errors = []
    for index, review_id in units:
        unit, unit_errors = _resolve_unit(
            args.project_root, index, review_id, args.round_number
        )
        errors.extend(unit_errors)
        resolved.append(unit)

    if errors:
        review_common.emit({"errors": errors, "units": resolved})
        return 1
    review_common.emit(
        {
            "roster": str(roster_file),
            "units": resolved,
            "actionable_total": sum(u["actionable"] for u in resolved),
        }
    )
    return 0


def build_parser():
    parser = argparse.ArgumentParser()
    parser.add_argument("project_root")
    parser.add_argument("roster_id")
    parser.add_argument("round_number", type=int)
    return parser


def run_cli(argv=None):
    return cmd_resolve(build_parser().parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(run_cli())
