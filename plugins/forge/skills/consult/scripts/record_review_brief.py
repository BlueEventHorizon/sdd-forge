#!/usr/bin/env python3
"""consult brief の要旨と推奨案を、consult topic ごとの独立した記録として書く。

review から委譲された consult が、1 つの consult topic の consult brief を作り終えたときに呼ぶ。
置き場は、渡されたディレクトリそのもの（レビューの作業フォルダ）であり、レビューの終わりに
一緒に消える。記録のファイル名は ``consult_brief_{通し番号}.json`` で、通し番号は置き場にある既存の
記録の最大の番号に 1 を足した値（無ければ ``1``）を、本 script が採る。

記録は ``review_id``・``finding_ids``・``sequence``（通し番号）・``summary``・``recommendation`` を持つ。
``finding_ids`` は所見の識別子の文字列で、重複を除き、渡された順を保つ。文字列として並べ替えると
``F16-10`` が ``F16-2`` の前に来るため、並べ替えない。``summary`` と ``recommendation`` は、渡された本文の
ファイルを UTF-8 で読んだ内容を、生成・要約・改変せずに入れる。

一時ファイルへ書いてから、記録のファイル名へハードリンクして公開する。ハードリンクは同じ名前が
既にあると失敗するので、先に作られた記録を上書きしない。採番から公開までの間に同じ名前が作られた
ときは、通し番号を 1 進めて公開をやり直す。成功したときだけ、受け渡し本文の 2 つのファイルを削除する。
失敗したときは、記録も一時ファイルも残さず、受け渡し本文も変えない。

本 script は REQ-045「採否を利用者に聞くときに渡すもの」の記録の実装
（DES-101「採否を聞くときに渡すもの」）である。

## 終了コード

| code | 意味                                                                          |
| ---- | ----------------------------------------------------------------------------- |
| 0    | 記録した（標準出力に ``{"path": "<記録の絶対パス>"}``）                       |
| 1    | 区別のないエラー（標準出力の ``errors`` に理由。記録も一時ファイルも残さない） |
| 2    | 引数を受理できない（``argparse``）                                            |

Usage:
    python3 record_review_brief.py RECORD_DIR --review-id THREAD-REQUEST \\
        --finding-ids ID [ID ...] --summary-file PATH --recommendation-file PATH
"""

import argparse
import json
import os
import re
import sys
import tempfile
from pathlib import Path

_RECORD_NAME = re.compile(r"consult_brief_([0-9]+)\.json")


def emit(payload):
    """結果を、JSON object 1 つとして標準出力へ出す。"""
    json.dump(payload, sys.stdout, ensure_ascii=False, sort_keys=True)
    sys.stdout.write("\n")


def fail(*messages):
    """失敗を、終了コード 1 と標準出力の ``errors`` で返す。戻り値を終了コードとして返すこと。"""
    emit({"errors": list(messages)})
    return 1


def argument_errors(args):
    """引数の誤りを、理由の一覧で返す。無ければ空配列。"""
    errors = []
    for label, value in (
        ("記録の置き場", args.record_dir),
        ("--summary-file", args.summary_file),
        ("--recommendation-file", args.recommendation_file),
    ):
        if not Path(value).is_absolute():
            errors.append(f"{label} は絶対パスで渡してください: {value}")
        elif not Path(value).exists():
            errors.append(f"{label} が実在しません: {value}")
    if Path(args.record_dir).is_file():
        errors.append(f"記録の置き場がディレクトリではありません: {args.record_dir}")
    if not args.review_id.strip():
        errors.append("--review-id が空です")
    if not all(v.strip() for v in args.finding_ids):
        errors.append("--finding-ids に空の識別子があります")
    return errors


def next_sequence(directory):
    """置き場にある既存の記録の最大の通し番号に 1 を足した値を返す。記録が無ければ 1。"""
    highest = 0
    for entry in directory.iterdir():
        match = _RECORD_NAME.fullmatch(entry.name)
        if match:
            highest = max(highest, int(match.group(1)))
    return highest + 1


def read_text(path, label):
    """本文のファイルを、加工せずに UTF-8 の文字列として読む。``(text, error)`` を返す。"""
    try:
        return Path(path).read_bytes().decode("utf-8"), None
    except (OSError, UnicodeDecodeError) as exc:
        return None, f"{label} を UTF-8 として読めません: {path} ({exc})"


def publish(directory, sequence, build_record):
    """一時ファイルへ書き、記録のファイル名へハードリンクして公開する。``(記録のパス, 通し番号)`` を返す。

    同じ名前が既にあれば、通し番号を 1 進めてやり直す。``build_record`` は通し番号から記録の内容を作る。
    一時ファイルは、成功しても失敗しても残さない。
    """
    fd, tmp = tempfile.mkstemp(
        dir=str(directory), prefix=".consult_brief.", suffix=".tmp"
    )
    tmp_path = Path(tmp)
    try:
        os.close(fd)
        while True:
            with open(tmp_path, "w", encoding="utf-8") as fh:
                json.dump(build_record(sequence), fh, ensure_ascii=False, indent=2)
                fh.write("\n")
            target = directory / f"consult_brief_{sequence}.json"
            try:
                os.link(tmp_path, target)
            except FileExistsError:
                sequence += 1
                continue
            return target, sequence
    finally:
        tmp_path.unlink(missing_ok=True)


def build_parser():
    parser = argparse.ArgumentParser()
    parser.add_argument("record_dir")
    parser.add_argument("--review-id", dest="review_id", required=True)
    parser.add_argument("--finding-ids", dest="finding_ids", nargs="+", required=True)
    parser.add_argument("--summary-file", dest="summary_file", required=True)
    parser.add_argument(
        "--recommendation-file", dest="recommendation_file", required=True
    )
    return parser


def run_cli(argv=None):
    args = build_parser().parse_args(argv)

    errors = argument_errors(args)
    if errors:
        return fail(*errors)

    directory = Path(args.record_dir)
    finding_ids = list(dict.fromkeys(args.finding_ids))
    summary, problem = read_text(args.summary_file, "--summary-file")
    if problem:
        return fail(problem)
    recommendation, problem = read_text(
        args.recommendation_file, "--recommendation-file"
    )
    if problem:
        return fail(problem)

    def build_record(sequence):
        return {
            "review_id": args.review_id,
            "finding_ids": finding_ids,
            "sequence": sequence,
            "summary": summary,
            "recommendation": recommendation,
        }

    try:
        target, _ = publish(directory, next_sequence(directory), build_record)
    except OSError as exc:
        return fail(f"記録を公開できません: {exc}")

    # 公開済みの記録は取り消さない。残った本文は、次の consult topic が上書きしてよい
    for path in (args.summary_file, args.recommendation_file):
        try:
            Path(path).unlink(missing_ok=True)
        except OSError:
            pass
    emit({"path": str(target)})
    return 0


if __name__ == "__main__":
    raise SystemExit(run_cli())
