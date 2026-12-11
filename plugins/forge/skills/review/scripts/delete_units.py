#!/usr/bin/env python3
"""単位の一覧に載った全単位の保持物と、一覧の置き場を削除する（DES-066 §3.15 M-40）。

``roster.json`` の各単位の ``review_id`` を、既存の ``delete_review.py`` で 1 つずつ削除する。
1 つが失敗しても残りを続け、失敗を ``errors`` に集める。失敗が 1 つも無かったときだけ、
``roster_id`` の置き場を ``delete_review.py`` で削除する（失敗があれば置き場を残し、再実行で
残りの ``review_id`` を特定できるようにする）。置き場が無くても成功する。``roster.json`` が無く
下書きだけのときは、単位の置き場はまだ無いので置き場だけを削除する。

``roster.json`` または ``roster_draft.json`` が存在するのに読めない（壊れている）ときは、
何も削除せずに失敗する。``roster.json`` があるときは、それを正とし、下書きは読まない
（公開直後の下書き削除の失敗で両方が残る場合がある）。

## 終了コード

| code | 意味                                                                                  |
| ---- | ------------------------------------------------------------------------------------- |
| 0    | 削除した、または置き場が無かった（標準出力は ``{}``）                                 |
| 1    | 区別のないエラー（標準出力の ``errors`` に理由。削除できない、一覧が壊れている等）    |
| 2    | 引数を受理できない（``argparse``）                                                    |

Usage:
    python3 delete_units.py PROJECT_ROOT ROSTER_ID
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import roster_store  # noqa: E402

review_common = roster_store.review_common

DELETE_REVIEW = (
    Path(__file__).resolve().parents[3] / "scripts" / "review" / "delete_review.py"
)


def _delete_one(project_root, dir_name):
    """``delete_review.py`` で ``dir_name`` の置き場を削除する。失敗の理由（自然文）を返す。成功なら ``None``。"""
    completed = subprocess.run(
        [sys.executable, str(DELETE_REVIEW), str(project_root), dir_name],
        capture_output=True,
        text=True,
    )
    if completed.returncode == 0:
        return None
    try:
        reasons = json.loads(completed.stdout)["errors"]
        detail = " / ".join(str(r) for r in reasons)
    except (ValueError, KeyError, TypeError):
        detail = (
            f"delete_review.py が exit {completed.returncode} で終了した: "
            f"{completed.stderr.strip() or completed.stdout.strip()}"
        )
    return detail


def _review_ids(roster):
    """公開済みの一覧から、削除する ``review_id`` を順に返す。形が不正なら ``ValueError``。"""
    ids = []
    for unit in roster["units"]:
        review_id = unit.get("review_id") if isinstance(unit, dict) else None
        if not isinstance(review_id, str) or not review_id:
            raise ValueError(f"review_id を持たない単位があります: {unit!r}")
        ids.append(review_id)
    return ids


def cmd_delete(args):
    reason = roster_store.invalid_roster_id(args.roster_id)
    if reason:
        return review_common.error(reason)
    base = roster_store.roster_dir(args.project_root, args.roster_id)
    if not base.exists():
        review_common.emit({})
        return 0

    roster_file = roster_store.roster_path(args.project_root, args.roster_id)
    draft_file = roster_store.draft_path(args.project_root, args.roster_id)
    review_ids = []
    if roster_file.exists():
        try:
            review_ids = _review_ids(roster_store.read_json(roster_file))
        except (OSError, ValueError) as exc:
            return review_common.error(
                f"単位の一覧を読めないため、何も削除しません: {exc}"
            )
    elif draft_file.exists():
        try:
            roster_store.read_json(draft_file)
        except (OSError, ValueError) as exc:
            return review_common.error(
                f"単位の一覧の下書きを読めないため、何も削除しません: {exc}"
            )

    errors = []
    for review_id in review_ids:
        detail = _delete_one(args.project_root, review_id)
        if detail:
            errors.append(
                f"単位の保持物を削除できません: review_id={review_id}: {detail}"
            )
    if errors:
        errors.append(
            f"roster_id の置き場を残しました（再実行で残りを削除できます）: roster_id={args.roster_id}"
        )
        return review_common.error(*errors)

    detail = _delete_one(args.project_root, args.roster_id)
    if detail:
        return review_common.error(
            f"roster_id の置き場を削除できません: roster_id={args.roster_id}: {detail}"
        )
    review_common.emit({})
    return 0


def build_parser():
    parser = argparse.ArgumentParser()
    parser.add_argument("project_root")
    parser.add_argument("roster_id")
    return parser


def run_cli(argv=None):
    return cmd_delete(build_parser().parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(run_cli())
