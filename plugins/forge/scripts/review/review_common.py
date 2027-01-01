#!/usr/bin/env python3
"""`/forge:review` と `/forge:start-implement` の script が共通で使う部品。

JSON の出力、失敗の返し方、一時ファイルを経由した公開を持つ。各 script が import して使う（直接実行はしない）。

置くのは、使い手が確定した部品だけである。後続の script が必要とする部品は、必要になった
ときにここへ足す。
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
