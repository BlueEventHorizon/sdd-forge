#!/usr/bin/env python3
"""実装戦略書の「調査した範囲」節が、入力のすべての文書と逆引きを記録しているかを検査する。

読んだことの自己申告を信じるのではなく、記録が欠けていること（読み飛ばし）だけを機械的に
検出する。文書は、ファイル名を含み、状態（読んだ / 読めなかった）を持つ行があれば記録済みと
する。逆引きは、該当なしも記録させる（記録が無いと、探したのか探さなかったのかを区別できない）。

戦略書を書くのは、`/forge:start-plan` を実行している主体である。本 script は、書き上げた後に
1 回呼ぶ。何も書き込まない。

検査して欠けが見つかっても、検査そのものは完了しているので、終了コードは 0 である。結果は
標準出力の ``complete``（欠けが無ければ真）と ``missing``（欠けている記録の自然文の配列）が持つ。

## 終了コード

| code | 意味                                                   |
| ---- | ------------------------------------------------------ |
| 0    | 検査が完了した（欠けの有無は ``complete`` が持つ）     |
| 1    | 区別のないエラー（戦略書を読めない等。``errors`` に理由） |
| 2    | 引数を受理できない（``argparse``）                     |

Usage:
    python3 check_strategy_survey.py --strategy PATH --doc PATH [--doc PATH ...]
"""

import argparse
import json
import sys
from pathlib import Path

SURVEY_HEADING = "## 調査した範囲"
SURVEY_STATES = ("読んだ", "読めなかった")
SURVEY_REVERSE_LOOKUP = "逆引き"


def _emit(payload):
    json.dump(payload, sys.stdout, ensure_ascii=False, sort_keys=True)
    sys.stdout.write("\n")


def survey_section(text):
    """戦略書から「調査した範囲」節の本文の行を取り出す。節が無ければ ``None``。"""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.strip() == SURVEY_HEADING:
            body = []
            for rest in lines[i + 1 :]:
                if rest.startswith("## "):
                    break
                body.append(rest)
            return body
    return None


def missing_records(strategy_text, docs):
    """「調査した範囲」節に欠けている記録を、自然文の配列で返す。欠けが無ければ空配列。"""
    section = survey_section(strategy_text)
    if section is None:
        return [f"戦略書に「{SURVEY_HEADING}」節がありません"]
    missing = []
    for doc in docs:
        name = Path(doc).name
        recorded = any(
            name in line and any(word in line for word in SURVEY_STATES)
            for line in section
        )
        if not recorded:
            missing.append(
                f"「{SURVEY_HEADING}」節に、状態（{' / '.join(SURVEY_STATES)}）を添えた記録がない文書があります: {doc}"
            )
    if not any(SURVEY_REVERSE_LOOKUP in line for line in section):
        missing.append(
            f"「{SURVEY_HEADING}」節に「{SURVEY_REVERSE_LOOKUP}」の記録がありません（該当なしも記録する）"
        )
    return missing


def build_parser():
    parser = argparse.ArgumentParser()
    parser.add_argument("--strategy", required=True, help="実装戦略書のパス")
    # 設計書は戦略の前提であり、入力の文書は必ず 1 件以上ある
    parser.add_argument(
        "--doc",
        action="append",
        required=True,
        help="戦略の入力にした文書のパス（要件定義書・設計書・関連する既存の仕様書・ルール文書）",
    )
    return parser


def run_cli(argv=None):
    args = build_parser().parse_args(argv)
    strategy = Path(args.strategy)
    try:
        text = strategy.read_text(encoding="utf-8")
    except (OSError, ValueError) as exc:
        _emit({"errors": [f"戦略書を読めません: {exc}"]})
        return 1
    missing = missing_records(text, args.doc)
    _emit({"complete": not missing, "missing": missing})
    return 0


if __name__ == "__main__":
    raise SystemExit(run_cli())
