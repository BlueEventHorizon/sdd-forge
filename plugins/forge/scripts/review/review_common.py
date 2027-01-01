#!/usr/bin/env python3
"""`/forge:review` と `/forge:start-implement` の script が共通で使う部品。

JSON の出力、失敗の返し方、一時ファイルを経由した公開と、レビューの置き場・結果の判定を持つ。
各 script が import して使う（直接実行はしない）。

レビューの置き場は ``<project_root>/.temp/forge/review/<review_id>/`` である。その中に、依頼 1 回ごとの
置き場 ``<round_number>/`` を作り、依頼（``review_request.json``）と結果（``review_result.json``）を置く。
"""

import json
import os
import sys
import tempfile
from pathlib import Path


def emit(payload):
    """成功の結果を、JSON object 1 つとして標準出力へ出す。"""
    json.dump(payload, sys.stdout, ensure_ascii=False, sort_keys=True)
    sys.stdout.write("\n")


def error(*messages):
    """失敗を、終了コード 1 と標準出力の ``errors`` で返す。戻り値を終了コードとして返すこと。"""
    emit({"errors": list(messages)})
    return 1


def publish_json(path, payload):
    """同じディレクトリの一時ファイルへ書いてから置き換え、1 回の操作で公開する。"""
    fd, tmp = tempfile.mkstemp(
        dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp"
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def non_absolute(values):
    """絶対パスでない値を、渡された順に返す。"""
    return [v for v in values if not Path(v).is_absolute()]


def invalid_dir_name(label, value):
    """値がディレクトリ名 1 つでないときの理由を返す。正しければ ``None``。

    パス区切り・``.``・``..``・空・NUL を含む値は、``.temp/forge/review/`` の外を指しうるため拒む。
    ``label`` は理由に載せる識別値の呼び名（例: ``review_id``）である。
    """
    if value in ("", ".", "..") or "/" in value or "\\" in value or "\0" in value:
        return f"{label} が不正です（ディレクトリ名 1 つでなければなりません）: {label}={value!r}"
    return None


REQUEST_FILE = "review_request.json"
RESULT_FILE = "review_result.json"
SIGNAL_FILE = "signal.txt"

# 結果が正常に終えたことを表す終了の値
NORMAL_EXIT = "0"


def review_dir(project_root, review_id):
    """``<project_root>/.temp/forge/review/<review_id>/`` を返す（実在は確かめない）。"""
    return Path(project_root).resolve() / ".temp" / "forge" / "review" / review_id


def round_dir(project_root, review_id, round_number):
    """ラウンドの置き場 ``<review_id>/<round_number>/`` を返す（実在は確かめない）。"""
    return review_dir(project_root, review_id) / str(round_number)


def load_result(round_path):
    """結果を読む。まだ無ければ ``None``。結果の形でなければ ``ValueError``。"""
    path = round_path / RESULT_FILE
    if not path.is_file():
        return None
    result = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(result, dict) or not isinstance(result.get("findings"), list):
        raise ValueError(f"{RESULT_FILE} は findings を持つ JSON object ではありません")
    return result


def result_problem(round_path):
    """結果が正常に終えた状態でなければ、その理由を返す。正常なら ``None``。

    所見が 0 件であることと、結果を受け取れていないことを、ここで区別する。
    """
    try:
        result = load_result(round_path)
    except (OSError, ValueError) as exc:
        return f"結果を読めません: {exc}"
    if result is None:
        return f"結果がありません: round_number={round_path.name}"
    if result.get("exit") != NORMAL_EXIT:
        return f"結果がエラーで終えています: {json.dumps(result.get('exit'), ensure_ascii=False)}"
    return None


def missing_round(project_root, review_id, round_number):
    """ラウンドの置き場が実在しないときの理由を返す。実在すれば ``None``。"""
    if not review_dir(project_root, review_id).is_dir():
        return f"review_id が保持されていません: review_id={review_id}"
    if not round_dir(project_root, review_id, round_number).is_dir():
        return f"ラウンドの置き場がありません: review_id={review_id} round_number={round_number}"
    return None
