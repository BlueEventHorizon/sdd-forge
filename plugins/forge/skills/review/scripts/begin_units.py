#!/usr/bin/env python3
"""単位の一覧を開始する（DES-066 §3.15 M-10）。

``roster_id`` を採番し、単位が 0 個の下書き（``roster_draft.json``）を作る。置き場を作れない
ときは、作りかけを残さず失敗する。

## 終了コード

| code | 意味                                                          |
| ---- | ------------------------------------------------------------- |
| 0    | 開始した（標準出力は ``{"roster_id": "<id>"}``）              |
| 1    | 区別のないエラー（標準出力の ``errors`` に理由）              |
| 2    | 引数を受理できない（``argparse``）                            |

Usage:
    python3 begin_units.py PROJECT_ROOT
"""

import argparse
import shutil
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import roster_store  # noqa: E402

review_common = roster_store.review_common


def cmd_begin(args):
    root = Path(args.project_root)
    if not root.is_dir():
        return review_common.error(
            f"project_root がディレクトリではありません: {args.project_root}"
        )
    roster_id = uuid.uuid4().hex
    path = roster_store.roster_dir(args.project_root, roster_id)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.mkdir()
    except OSError as exc:
        return review_common.error(f"単位の一覧の置き場を作れません: {exc}")
    try:
        roster_store.write_draft(args.project_root, roster_id, {"units": []})
    except OSError as exc:
        shutil.rmtree(path, ignore_errors=True)
        return review_common.error(f"単位の一覧の下書きを作れません: {exc}")
    review_common.emit({"roster_id": roster_id})
    return 0


def build_parser():
    parser = argparse.ArgumentParser()
    parser.add_argument("project_root")
    return parser


def run_cli(argv=None):
    return cmd_begin(build_parser().parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(run_cli())
