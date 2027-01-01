#!/usr/bin/env python3
"""次のラウンドの置き場を作る。依頼は作らない。

その回の結果が正常に終えていることを確かめ、``<round_number + 1>/`` を作る。次のラウンドの置き場が既に存在すれば、
上書きせず失敗する（``mkdir`` の ``FileExistsError`` で判定する）。

## 終了コード

| code | 意味                                                                                       |
| ---- | ------------------------------------------------------------------------------------------ |
| 0    | 作った（標準出力は ``{"round_number": <次の値>}``）                                        |
| 1    | 区別のないエラー（標準出力の ``errors`` に理由。結果が正常でない、次の置き場が既にある場合） |
| 2    | 引数を受理できない（``argparse``）                                                         |

Usage:
    python3 advance_round.py PROJECT_ROOT REVIEW_ID ROUND_NUMBER
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import review_common  # noqa: E402


def cmd_advance(args):
    reason = review_common.missing_round(
        args.project_root, args.review_id, args.round_number
    )
    if reason:
        return review_common.error(reason)
    round_path = review_common.round_dir(
        args.project_root, args.review_id, args.round_number
    )
    if reason := review_common.result_problem(round_path):
        return review_common.error(reason)

    next_number = args.round_number + 1
    next_path = review_common.round_dir(args.project_root, args.review_id, next_number)
    try:
        next_path.mkdir()
    except FileExistsError:
        return review_common.error(
            f"次のラウンドの置き場が既にあります: review_id={args.review_id} round_number={next_number}"
        )
    except OSError as exc:
        return review_common.error(f"次のラウンドの置き場を作れません: {exc}")

    review_common.emit({"round_number": next_number})
    return 0


def build_parser():
    parser = argparse.ArgumentParser()
    parser.add_argument("project_root")
    parser.add_argument("review_id")
    parser.add_argument("round_number", type=int)
    return parser


def run_cli(argv=None):
    return cmd_advance(build_parser().parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(run_cli())
