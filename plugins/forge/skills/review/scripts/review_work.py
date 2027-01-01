#!/usr/bin/env python3
"""1 回のレビューの間だけ要る作業フォルダを作り、対象の一覧を書き、終わりに消す。

    review_work.py begin       --project-root <パス> --session <ID>
    review_work.py put-targets --project-root <パス> --session <ID>  < resolve_targets.py の出力
    review_work.py end         --project-root <パス> --session <ID>

作業フォルダは `<project_root>/.temp/forge/review/work_<session>/` である。

| 操作          | 動作                                                         | 成功の出力                                   |
| ------------- | ------------------------------------------------------------ | -------------------------------------------- |
| `begin`       | 作業フォルダを作る。すでにあれば、中身に触れずに 3 で返す    | `{"work_dir": "<絶対パス>"}`                 |
| `put-targets` | 標準入力の `files` を `targets.json` に書く。あれば置き換える | `{"targets_path": "<絶対パス>", "count": n}` |
| `end`         | 作業フォルダを消す。無ければ何もしない                       | `{"removed": <消したか>}`                    |

`targets.json` は `{"files": ["<プロジェクトルートからのパス>", ...]}` の形である。

## 終了コード

| code | 意味                                                                                 |
| ---- | ------------------------------------------------------------------------------------ |
| 0    | 操作が完了した（`end` で、作業フォルダが無かったときを含む）                         |
| 1    | 区別のないエラー（対象の列挙の失敗、読めない入力、作成・書き込み・削除の失敗など）   |
| 2    | 引数を受理できない（`argparse`）                                                     |
| 3    | 同じセッションの作業フォルダがすでにある（`begin`）。中断したか、実行中のレビューのもの |

0 以外（2 を除く）は、標準出力に `errors` を持つ JSON を出す。
"""

import argparse
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts" / "review"))

from review_common import emit, error, publish_json  # noqa: E402

EXIT_EXISTS = 3


def run_begin(work_dir):
    work_dir.parent.mkdir(parents=True, exist_ok=True)
    try:
        work_dir.mkdir()
    except FileExistsError:
        emit({"errors": [f"同じセッションの作業フォルダがすでにあります: {work_dir}"]})
        return EXIT_EXISTS
    emit({"work_dir": str(work_dir)})
    return 0


def run_put_targets(work_dir):
    try:
        listed = json.loads(sys.stdin.buffer.read())
    except ValueError as exc:
        return error(f"標準入力を JSON として読めません: {exc}")
    if not isinstance(listed, dict):
        return error("標準入力が JSON object ではありません")
    if listed.get("status") == "error":
        return error(str(listed.get("error") or "対象の列挙が、理由を示さずに失敗した"))
    files = listed.get("files")
    if not isinstance(files, list) or not all(isinstance(f, str) for f in files):
        return error("標準入力に、パスの配列 files がありません")
    if not work_dir.is_dir():
        return error(f"作業フォルダがありません: {work_dir}")
    path = work_dir / "targets.json"
    publish_json(path, {"files": files})
    emit({"targets_path": str(path), "count": len(files)})
    return 0


def run_end(work_dir):
    try:
        shutil.rmtree(work_dir)
    except FileNotFoundError:
        emit({"removed": False})
        return 0
    emit({"removed": True})
    return 0


COMMANDS = {"begin": run_begin, "put-targets": run_put_targets, "end": run_end}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for name in COMMANDS:
        command = commands.add_parser(name)
        command.add_argument("--project-root", required=True)
        command.add_argument("--session", required=True)
    args = parser.parse_args(argv)

    if not args.session or any(char in args.session for char in "/\\\0"):
        return error(
            "--session は、空でなく、/ と \\ と NUL を含まない値でなければなりません"
        )
    root = Path(args.project_root).resolve()
    if not root.is_dir():
        return error(f"プロジェクトルートが実在しません: {args.project_root}")
    work_dir = root / ".temp" / "forge" / "review" / f"work_{args.session}"
    try:
        return COMMANDS[args.command](work_dir)
    except (OSError, ValueError) as exc:
        return error(f"{args.command} に失敗しました: {exc}")


if __name__ == "__main__":
    sys.exit(main())
