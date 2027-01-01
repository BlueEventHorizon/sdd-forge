#!/usr/bin/env python3
"""レビュー本体が、結果の絶対パスを得る。結果の本文は返さない。

正常に終えた結果があるときだけパスを返す。結果が無い・読めない・エラーで終えたときは失敗するので、
所見が 0 件であることと取り違えない。

## 終了コード

| code | 意味                                                       |
| ---- | ---------------------------------------------------------- |
| 0    | 読み出せる（標準出力は ``{"path": "<絶対パス>"}``）        |
| 1    | 読み出せない（標準出力の ``errors`` に理由）               |
| 2    | 引数を受理できない（``argparse``）                         |

Usage:
    python3 body_resolve_findings.py PROJECT_ROOT REVIEW_ID ROUND_NUMBER
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import review_common  # noqa: E402


def run_cli(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("project_root")
    parser.add_argument("review_id")
    parser.add_argument("round_number", type=int)
    args = parser.parse_args(argv)
    position = (args.project_root, args.review_id, args.round_number)
    round_path = review_common.round_dir(*position)
    reason = review_common.missing_round(*position) or review_common.result_problem(
        round_path
    )
    if reason:
        return review_common.error(reason)
    review_common.emit({"path": str(round_path / review_common.RESULT_FILE)})
    return 0


if __name__ == "__main__":
    raise SystemExit(run_cli())
