#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""差分 feature の一時マーカー（`feature_type` と `feature_note`）を、文書の frontmatter へ書き込む。

付与する文言の正本は `docs/frontmatter_format.md` の §1.1 である。要件定義書と設計書で同じ文言を使うため、
文書の種別は受け取らない。本 script は、その節の yaml コードブロックを読んで書き込む（文言を script に複製しない）。
書き込んだ後、`feature_marker.py` の判定関数で、マーカーが読み取れることを検証する。
読み取れなければ、書き込みを取り消して失敗にする。

標準ライブラリのみで実装する（PyYAML 禁止）。

使用例:
    python3 add_feature_marker.py docs/specs/x/requirements/REQ-001_x.md

## 終了コード

| code | 意味                                                                           |
| ---- | ------------------------------------------------------------------------------ |
| 0    | マーカーが付いた（付与済みだった場合を含む。`action` が `added` か `already`） |
| 1    | 付与できなかった（理由は JSON の `errors`）。文書は書き換えていない（書き込みの取り消しにも失敗したときは、その旨を `errors` に載せる） |
| 2    | 引数を受理できない（`argparse`）                                               |
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import feature_marker  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from newline import detect_newline  # noqa: E402

_FRONTMATTER_DELIMITER = "---"
_FORMAT_DOC = Path(__file__).resolve().parents[2] / "docs" / "frontmatter_format.md"
_HEADING_PREFIX = "### 1.1 "


def load_marker_lines():
    """`frontmatter_format.md` §1.1 の yaml ブロックから、`---` を除いた行を返す。"""
    try:
        lines = _FORMAT_DOC.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise ValueError(f"{_FORMAT_DOC}: 読み取りに失敗: {exc.strerror or exc}")

    start = next(
        (i for i, ln in enumerate(lines) if ln.startswith(_HEADING_PREFIX)), None
    )
    if start is None:
        raise ValueError(
            f"{_FORMAT_DOC}: 見出し {_HEADING_PREFIX.strip()!r} がありません"
        )

    fence_open = next(
        (i for i in range(start + 1, len(lines)) if lines[i].strip() == "```yaml"),
        None,
    )
    if fence_open is None:
        raise ValueError(f"{_FORMAT_DOC}: §1.1 に yaml ブロックがありません")
    fence_close = next(
        (i for i in range(fence_open + 1, len(lines)) if lines[i].strip() == "```"),
        None,
    )
    if fence_close is None:
        raise ValueError(f"{_FORMAT_DOC}: §1.1 の yaml ブロックが閉じていません")

    block = lines[fence_open + 1 : fence_close]
    if (
        len(block) < 3
        or block[0].strip() != _FRONTMATTER_DELIMITER
        or block[-1].strip() != _FRONTMATTER_DELIMITER
    ):
        raise ValueError(
            f"{_FORMAT_DOC}: §1.1 の yaml ブロックが frontmatter の形ではありません"
        )
    body = block[1:-1]
    if not any(ln.startswith("feature_type:") for ln in body):
        raise ValueError(f"{_FORMAT_DOC}: §1.1 に feature_type がありません")
    return body


def insert_marker(text, marker_lines):
    """マーカーを足した本文を返す。frontmatter があればその内側へ、無ければ先頭へ新設する。"""
    eol = detect_newline(text)
    added = "".join(f"{ln}{eol}" for ln in marker_lines)
    lines = text.splitlines(keepends=True)
    if lines and lines[0].strip() == _FRONTMATTER_DELIMITER:
        return lines[0] + added + "".join(lines[1:])
    return (
        f"{_FRONTMATTER_DELIMITER}{eol}{added}{_FRONTMATTER_DELIMITER}{eol}{eol}{text}"
    )


def add_marker(path):
    """`(結果の辞書, エラーの配列)` を返す。エラーがあるとき、文書は書き換えていない。"""
    has_marker, error = feature_marker.classify_feature_marker(path)
    if error is not None:
        return None, [error]
    if has_marker:
        return {"path": str(path), "action": "already"}, []

    try:
        marker_lines = load_marker_lines()
    except ValueError as exc:
        return None, [str(exc)]

    try:
        original = Path(path).read_text(encoding="utf-8", newline="")
        Path(path).write_text(
            insert_marker(original, marker_lines), encoding="utf-8", newline=""
        )
    except OSError as exc:
        return None, [f"{path}: 書き込みに失敗しました（{exc.strerror or exc}）"]

    verified, error = feature_marker.classify_feature_marker(path)
    if error is not None or not verified:
        reason = error or "書き込んだマーカーを読み取れません"
        try:
            Path(path).write_text(original, encoding="utf-8", newline="")
        except OSError as exc:
            return None, [
                f"{path}: マーカーの付与を検証できず、書き込みの取り消しにも失敗しました。"
                f"文書は書き換わった状態です（{reason}／{exc.strerror or exc}）"
            ]
        return None, [
            f"{path}: マーカーの付与を検証できず、書き込みを取り消しました（{reason}）"
        ]
    return {"path": str(path), "action": "added"}, []


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="文書の frontmatter へ、差分 feature の一時マーカーを書き込む"
    )
    parser.add_argument("path", help="マーカーを付ける文書（要件定義書・設計書）のパス")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    result, errors = add_marker(args.path)
    if errors:
        print(
            json.dumps(
                {"status": "error", "errors": errors}, ensure_ascii=False, indent=2
            )
        )
        return 1
    print(json.dumps({"status": "ok", **result}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
