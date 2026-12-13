#!/usr/bin/env python3
"""reviewer の所見一式を検証し、正常終了の値と一緒に公開する。

標準入力は ``[{"location": ["/abs/path:1"], "body": "本文"}, ...]``。
所見なしは明示的な ``[]`` とし、入力なしを空配列には置き換えない。

## 終了コード

| code | 意味                                                         |
| ---- | ------------------------------------------------------------ |
| 0    | 封緘した（標準出力は ``{}``）                                |
| 1    | 区別のないエラー（標準出力の ``errors`` に理由。封緘済みを含む） |
| 2    | 引数を受理できない（``argparse``）                           |

Usage:
    python3 reviewer_finish.py PROJECT_ROOT REVIEW_ID ROUND_NUMBER
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from append_result import finding_location_errors, take_finding_id  # noqa: E402
import review_common  # noqa: E402


def _read_findings():
    try:
        findings = json.load(sys.stdin)
    except (ValueError, OSError) as exc:
        raise ValueError(f"標準入力の所見一覧を読めません: {exc}") from exc
    if not isinstance(findings, list):
        raise ValueError("所見一覧は JSON 配列で渡してください")
    for index, finding in enumerate(findings, start=1):
        if not isinstance(finding, dict) or set(finding) != {"location", "body"}:
            raise ValueError(f"所見 {index} は location と body を持つ必要があります")
        locations = finding["location"]
        if (
            not isinstance(locations, list)
            or not locations
            or any(not isinstance(loc, str) or not loc for loc in locations)
        ):
            raise ValueError(f"所見 {index} の location は空でない位置の配列です")
        if errors := finding_location_errors(locations):
            raise ValueError(f"所見 {index}: {errors[0]}")
        if not isinstance(finding["body"], str) or not finding["body"].strip():
            raise ValueError(f"所見 {index} の body が空か文字列ではありません")
    return findings


def run_cli(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("project_root")
    parser.add_argument("review_id")
    parser.add_argument("round_number", type=int)
    args = parser.parse_args(argv)
    round_path = review_common.round_dir(
        args.project_root, args.review_id, args.round_number
    )
    if not round_path.is_dir():
        return review_common.error("ラウンドの置き場がありません")

    try:
        existing = review_common.load_result(round_path)
        if existing is not None:
            if review_common.is_sealed(existing):
                return review_common.error("所見の結果は既に封緘済みです")
            return review_common.error(
                "所見の追記が残っています。新しいレビューを起動してください"
            )
        findings = _read_findings()
        if findings:
            first_id, problem = take_finding_id(round_path.parent)
            if problem:
                return review_common.error(problem)
            findings = [
                {"finding_id": finding_id, **finding}
                for finding_id, finding in enumerate(findings, first_id)
            ]
        review_common.publish_json(
            round_path / review_common.RESULT_FILE,
            {"findings": findings, "exit": review_common.NORMAL_EXIT},
        )
    except (OSError, ValueError) as exc:
        return review_common.error(f"所見の結果を公開できません: {exc}")

    review_common.emit({})
    return 0


if __name__ == "__main__":
    raise SystemExit(run_cli())
