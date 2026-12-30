#!/usr/bin/env python3
"""網羅を検証して、単位ごとに依頼を公開し、単位の一覧を公開する（DES-066 §3.15 M-12・M-13・M-14）。

対象を ``resolve_targets`` で再び列挙し、全単位の持ち分（``owned``）の和集合と照合する
（漏れた対象・対象でない持ち分を両方検出する。重複は許す）。通ったときだけ、単位ごとに既存の
``publish_request.py`` で依頼を公開し、最後に ``roster.json`` を公開して下書きを削除する。
全か無かである。途中で失敗したら、公開済みの単位を ``delete_review.py`` で削除する。元の入力
（``--focus-file``・``--scope-file``）は失敗時には削除しない。下書きと ``roster_id`` の置き場は残す。
成功したときだけ、元の入力を削除する（D-7）。全単位へ同じ重点観点・到達目標の内容を載せる。

## 終了コード

| code | 意味                                                               |
| ---- | ------------------------------------------------------------------ |
| 0    | 全単位の依頼と ``roster.json`` を公開した                          |
| 1    | 区別のないエラー（標準出力の ``errors`` に理由）。依頼は 1 つも残らない |
| 2    | 引数を受理できない（``argparse``）                                 |

標準出力（成功）は ``{"round_number": 1, "units": [{"unit_index": n, "review_id": "<id>"}, ...]}``
（``unit_index`` の昇順）である。

Usage:
    python3 publish_units.py PROJECT_ROOT ROSTER_ID --mode diff|branch|files|dirs \\
        [--files a,b] [--dirs d1,d2] [--base-branch B] [--focus-file F] [--scope-file S]
"""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import resolve_targets  # noqa: E402
import roster_store  # noqa: E402

review_common = roster_store.review_common

SHARED_SCRIPTS = Path(__file__).resolve().parents[3] / "scripts" / "review"
PUBLISH_REQUEST = SHARED_SCRIPTS / "publish_request.py"
DELETE_REVIEW = SHARED_SCRIPTS / "delete_review.py"
FIRST_ROUND = 1


def _warn(message):
    print(message, file=sys.stderr)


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
        return f"{script_name} が失敗しました: " + " / ".join(
            str(e) for e in payload["errors"]
        )
    if code == 1:
        return f"{script_name} が失敗しました（errors を返していません）"
    return f"{script_name} が想定外の終了コードで終えました（script の不具合）: exit={code}"


def _publish_one(project_root, unit, focus_file, scope_file):
    """単位 1 つの依頼を公開する（M-14）。``(review_id, 失敗の理由 か None)`` を返す。"""
    argv = [str(project_root), "--paths", *unit["owned"]]
    if unit["reference_ids"]:
        argv += ["--reference-ids", *unit["reference_ids"]]
    if focus_file is not None:
        argv += ["--focus-file", focus_file]
    if scope_file is not None:
        argv += ["--scope-file", scope_file]
    code, payload = _call_script(PUBLISH_REQUEST, *argv)
    if code != 0:
        return None, _failure_reason("publish_request.py", code, payload)
    review_id = payload.get("review_id") if isinstance(payload, dict) else None
    if not isinstance(review_id, str) or not review_id:
        return None, "publish_request.py が review_id を返しませんでした"
    return review_id, None


def _delete_published(project_root, review_ids):
    """公開済みの単位をすべて削除する。削除できなかったものの理由を返す。"""
    errors = []
    for review_id in review_ids:
        code, payload = _call_script(DELETE_REVIEW, str(project_root), review_id)
        if code != 0:
            errors.append(
                f"公開済みの単位を削除できません: review_id={review_id}: "
                + _failure_reason("delete_review.py", code, payload)
            )
    return errors


def _check_roster(args):
    """公開の前提（置き場・下書き・未公開・単位 1 つ以上）を確かめる。``(下書き, 理由の配列)``。"""
    reason = roster_store.invalid_roster_id(args.roster_id)
    if reason:
        return None, [reason]
    if not roster_store.roster_dir(args.project_root, args.roster_id).is_dir():
        return None, [f"単位の一覧の置き場がありません: roster_id={args.roster_id}"]
    if roster_store.roster_path(args.project_root, args.roster_id).exists():
        return None, [f"単位の一覧は公開済みです: roster_id={args.roster_id}"]
    if not roster_store.draft_path(args.project_root, args.roster_id).is_file():
        return None, [f"単位の一覧の下書きがありません: roster_id={args.roster_id}"]
    try:
        draft = roster_store.read_draft(args.project_root, args.roster_id)
    except (OSError, ValueError) as exc:
        return None, [f"単位の一覧の下書きを読めません: {exc}"]
    if not draft["units"]:
        return None, [f"下書きに単位が 1 つもありません: roster_id={args.roster_id}"]
    return draft, []


def _enumerate_targets(args):
    """対象を再び列挙し、絶対パスの集合を返す。``(集合 か None, 理由 か None)``。"""
    result = resolve_targets.resolve_targets(
        args.mode, Path(args.project_root), args.files, args.dirs, args.base_branch
    )
    if result.get("status") == "error":
        return None, f"対象を列挙できません: {result.get('error')}"
    return {
        roster_store.normalize(os.path.join(args.project_root, p))
        for p in result["files"]
    }, None


def _check_coverage(targets, units):
    """漏れた対象と、対象でない持ち分の理由を返す（M-13。重複は許す）。"""
    owned = {p for unit in units for p in unit["owned"]}
    errors = []
    missing = sorted(targets - owned)
    extra = sorted(owned - targets)
    if missing:
        errors.append(
            "持ち分に入っていない対象があります（漏れ）: " + ", ".join(missing)
        )
    if extra:
        errors.append(
            "対象でないファイルが持ち分に入っています（余り）: " + ", ".join(extra)
        )
    return errors


def cmd_publish(args):
    draft, errors = _check_roster(args)
    if errors:
        return review_common.error(*errors)

    targets, reason = _enumerate_targets(args)
    if reason:
        return review_common.error(reason)

    units = sorted(draft["units"], key=lambda u: u["unit_index"])
    errors = _check_coverage(targets, units)
    if errors:
        return review_common.error(*errors)

    published = []
    failure = None
    for unit in units:
        review_id, failure = _publish_one(
            args.project_root, unit, args.focus_file, args.scope_file
        )
        if failure:
            break
        published.append({"unit_index": unit["unit_index"], "review_id": review_id})

    if failure is None:
        roster = {
            "units": [
                {
                    "unit_index": unit["unit_index"],
                    "review_id": item["review_id"],
                    "owned": unit["owned"],
                }
                for unit, item in zip(units, published)
            ]
        }
        try:
            review_common.publish_json(
                roster_store.roster_path(args.project_root, args.roster_id), roster
            )
        except OSError as exc:
            failure = f"単位の一覧を公開できません: {exc}"

    if failure is not None:
        errors = [failure]
        errors += _delete_published(
            args.project_root, [item["review_id"] for item in published]
        )
        return review_common.error(*errors)

    try:
        roster_store.draft_path(args.project_root, args.roster_id).unlink()
    except OSError as exc:
        _warn(f"下書きを削除できませんでした（公開済みとして扱います）: {exc}")
    for file_path in (args.focus_file, args.scope_file):
        if file_path is None:
            continue
        try:
            Path(file_path).unlink()
        except OSError as exc:
            _warn(f"入力ファイルを削除できませんでした: {file_path}: {exc}")

    review_common.emit({"round_number": FIRST_ROUND, "units": published})
    return 0


def build_parser():
    parser = argparse.ArgumentParser()
    parser.add_argument("project_root")
    parser.add_argument("roster_id")
    parser.add_argument(
        "--mode", required=True, choices=["diff", "branch", "files", "dirs"]
    )
    parser.add_argument("--files", default=None)
    parser.add_argument("--dirs", default=None)
    parser.add_argument("--base-branch", default=None)
    parser.add_argument("--focus-file", default=None)
    parser.add_argument("--scope-file", default=None)
    return parser


def run_cli(argv=None):
    return cmd_publish(build_parser().parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(run_cli())
