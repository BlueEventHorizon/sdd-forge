#!/usr/bin/env python3
"""常駐レビュアーの結果を検証し、所見の番号を付けて、正常終了の値と一緒に公開する。

標準入力は ``{"findings": [...], "unverified": [...]}``。所見なしは明示的な ``[]`` とし、入力なしを
空配列には置き換えない。1 件でも誤りがあれば何も書かず、誤りをすべて返すので、直して渡し直せる。

見るのは、レビュー本体が評価するのに要る項目がそろっているかだけである。所見の中身と程度
（``level``）は検査しない。評価するのはレビュー本体である。

``finding_id`` は、そのレビューのすべての回の所見に現れる番号の最大値の次から付ける。

## 終了コード

| code | 意味                                                               |
| ---- | ------------------------------------------------------------------ |
| 0    | 公開した（標準出力は ``{}``）                                      |
| 1    | 区別のないエラー（標準出力の ``errors`` に理由。公開済みを含む）   |
| 2    | 引数を受理できない（``argparse``）                                 |

Usage:
    python3 reviewer_finish.py PROJECT_ROOT REVIEW_ID ROUND_NUMBER < 結果の JSON
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import review_common  # noqa: E402

# 位置を特定できないとき、位置として持つ唯一の値
UNKNOWN_LOCATION = "位置未確定"
TEXT_FIELDS = ("problem", "scenario", "impact", "evidence", "fix")


def _is_text(value):
    return isinstance(value, str) and bool(value.strip())


def _finding_errors(index, finding):
    if not isinstance(finding, dict):
        return [f"所見 {index} が JSON object ではありません"]
    errors = [
        f"所見 {index} に {name} がありません"
        for name in TEXT_FIELDS
        if not _is_text(finding.get(name))
    ]
    locations = finding.get("location")
    if (
        not isinstance(locations, list)
        or not locations
        or not all(map(_is_text, locations))
    ):
        errors.append(f"所見 {index} の location は、空でない位置の配列です")
    elif bad := review_common.non_absolute(
        [value for value in locations if value != UNKNOWN_LOCATION]
    ):
        errors.append(
            f"所見 {index} の location は絶対パスで渡してください: {', '.join(bad)}"
        )
    return errors


def result_errors(result):
    """結果の誤りを、すべて返す。無ければ空配列。"""
    if not isinstance(result, dict):
        return ["結果が JSON object ではありません"]
    errors = []
    findings = result.get("findings")
    if not isinstance(findings, list):
        errors.append("findings の配列がありません")
    else:
        for index, finding in enumerate(findings, start=1):
            errors += _finding_errors(index, finding)
    unverified = result.get("unverified")
    if not isinstance(unverified, list) or not all(map(_is_text, unverified)):
        errors.append("unverified の、文字列の配列がありません")
    return errors


def next_finding_id(review_path):
    highest = 0
    for round_path in review_path.iterdir():
        if round_path.is_dir() and round_path.name.isdigit():
            result = review_common.load_result(round_path) or {"findings": []}
            highest = max(
                [highest, *(finding["finding_id"] for finding in result["findings"])]
            )
    return highest + 1


def publish_result(round_path, result):
    """結果を検証して公開する。誤りの一覧を返す。公開したら空配列。"""
    if review_common.load_result(round_path) is not None:
        return ["この回の結果は、公開済みです"]
    if errors := result_errors(result):
        return errors
    first_id = next_finding_id(round_path.parent)
    findings = [
        {**finding, "finding_id": finding_id}
        for finding_id, finding in enumerate(result["findings"], first_id)
    ]
    review_common.publish_json(
        round_path / review_common.RESULT_FILE,
        {
            "findings": findings,
            "unverified": result["unverified"],
            "exit": review_common.NORMAL_EXIT,
        },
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
        result = json.loads(sys.stdin.buffer.read())
    except ValueError as exc:
        return review_common.error(f"標準入力を JSON として読めません: {exc}")
    try:
        errors = publish_result(review_common.round_dir(*position), result)
    except (OSError, ValueError, KeyError) as exc:
        return review_common.error(f"結果を公開できません: {exc!r}")
    if errors:
        return review_common.error(*errors)
    review_common.emit({})
    return 0


if __name__ == "__main__":
    raise SystemExit(run_cli())
