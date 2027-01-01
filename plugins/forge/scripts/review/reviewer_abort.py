#!/usr/bin/env python3
"""常駐レビュアーが、対象を読めなかったことを、終了の値 ``target_unreadable`` で記録する。

標準出力と終了コードは ``reviewer_finish.py`` と同じである。

Usage:
    python3 reviewer_abort.py PROJECT_ROOT REVIEW_ID ROUND_NUMBER
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import review_common  # noqa: E402

TARGET_UNREADABLE = "target_unreadable"


def publish_unreadable(round_path):
    """対象を読めなかったことを公開する。誤りの一覧を返す。公開したら空配列。"""
    if review_common.load_result(round_path) is not None:
        return ["この回の結果は、公開済みです"]
    review_common.publish_json(
        round_path / review_common.RESULT_FILE,
        {"findings": [], "unverified": [], "exit": TARGET_UNREADABLE},
    )
    return []


def run_cli(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("project_root")
    parser.add_argument("review_id")
    parser.add_argument("round_number", type=int)
    args = parser.parse_args(argv)
    position = (args.project_root, args.review_id, args.round_number)
    if reason := review_common.missing_round(*position):
        return review_common.error(reason)
    try:
        errors = publish_unreadable(review_common.round_dir(*position))
    except (OSError, ValueError) as exc:
        return review_common.error(f"結果を公開できません: {exc}")
    if errors:
        return review_common.error(*errors)
    review_common.emit({})
    return 0


if __name__ == "__main__":
    raise SystemExit(run_cli())
