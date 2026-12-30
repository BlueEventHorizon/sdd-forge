#!/usr/bin/env python3
"""単位の一覧の下書きへ、単位を 1 つ足す（DES-066 §3.15 M-11）。

下書きの末尾へ単位を足し、``unit_index``（1 から連番）を振る。既存の単位は変えない。
次のとき、下書きを変えずに失敗する: ``roster_id`` が不正、公開済み、下書きが無い、持ち分のパスが
絶対でない、実在するファイルでない、``--owned`` が空、``--reference-ids`` に空・空白を含む値がある。
直すには作り直す（上書き・修正の操作を持たない）。

参照は、DLID（``--reference-ids``。文書 ID かセクション ID）で指す。パスで指す参照は受け付けない。
DLID が指す先の実在は確かめない（確かめるのは ``/forge:resolve-db-ids`` であり、読む主体が読む
時点で解決する）。DLID は重複を除き、渡した順を保つ。

## 終了コード

| code | 意味                                                         |
| ---- | ------------------------------------------------------------ |
| 0    | 足した（標準出力は ``{"unit_index": n}``）                   |
| 1    | 区別のないエラー（標準出力の ``errors`` に理由）             |
| 2    | 引数を受理できない（``argparse``。``--owned`` の指定が無い場合） |

Usage:
    python3 add_unit.py PROJECT_ROOT ROSTER_ID --owned P [P ...] [--reference-ids ID [ID ...]]
"""

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import roster_store  # noqa: E402

review_common = roster_store.review_common


def _validate_paths(owned):
    """持ち分のパスの問題を、すべて返す（なければ空）。"""
    errors = [
        f"owned のパスが絶対パスではありません: {value}"
        for value in roster_store.non_absolute(owned)
    ]
    if errors:
        return errors
    return [
        f"owned のパスが実在するファイルではありません: {value}"
        for value in owned
        if not os.path.isfile(value)
    ]


def cmd_add(args):
    reason = roster_store.invalid_roster_id(args.roster_id)
    if reason:
        return review_common.error(reason)
    if roster_store.roster_path(args.project_root, args.roster_id).exists():
        return review_common.error(
            f"単位の一覧は公開済みです: roster_id={args.roster_id}"
        )
    if not roster_store.draft_path(args.project_root, args.roster_id).is_file():
        return review_common.error(
            f"単位の一覧の下書きがありません: roster_id={args.roster_id}"
        )
    if not args.owned:
        return review_common.error("--owned に 1 つ以上のパスが要ります")
    owned = [roster_store.normalize(p) for p in args.owned]
    reference_ids = list(dict.fromkeys(args.reference_ids))
    errors = _validate_paths(owned)
    for value in reference_ids:
        if not value or value != value.strip() or len(value.split()) != 1:
            errors.append(f"reference-ids の値が DLID 1 つではありません: {value!r}")
    if errors:
        return review_common.error(*errors)
    try:
        draft = roster_store.read_draft(args.project_root, args.roster_id)
    except (OSError, ValueError) as exc:
        return review_common.error(f"単位の一覧の下書きを読めません: {exc}")
    unit_index = len(draft["units"]) + 1
    draft["units"].append(
        {
            "unit_index": unit_index,
            "owned": owned,
            "reference_ids": reference_ids,
        }
    )
    try:
        roster_store.write_draft(args.project_root, args.roster_id, draft)
    except OSError as exc:
        return review_common.error(f"単位の一覧の下書きを書けません: {exc}")
    review_common.emit({"unit_index": unit_index})
    return 0


def build_parser():
    parser = argparse.ArgumentParser()
    parser.add_argument("project_root")
    parser.add_argument("roster_id")
    # nargs="*": --owned が値なしのときも引数の誤り（2）にせず、空として拒む（1）
    parser.add_argument("--owned", nargs="*", action="extend", required=True)
    parser.add_argument("--reference-ids", nargs="*", action="extend", default=[])
    return parser


def run_cli(argv=None):
    return cmd_add(build_parser().parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(run_cli())
