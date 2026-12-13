#!/usr/bin/env python3
"""Markdown 文書のリファレンスリンクから、参照先の文書検索の識別子を求める共通部品。

複数の script が同じ読み方を使うため、ここに置く（start-implement の必読の収集と、要件・設計・計画の
対応を求める処理）。

- リンクの定義（`[ラベル]: 参照先 "title"`）の title は、doc-link の参照の記録
  `"<内容ハッシュ> <識別子>"` である。この形の title を持つ定義だけを、識別子を持つ参照として扱う
- 範囲の中で使われたリンク（`[表示名][ラベル]` と `[ラベル][]`）のラベルを、文書全体の定義で引く
- コードブロックの中と、リンクの定義の行は、使われたリンクとして数えない
- 識別子の形式は検査しない（形式は文書検索の側が決める）

CLI を持たない。import して使う。
"""

import re

from markdown_sections import FENCE

_DEFINITION = re.compile(r'^ {0,3}\[([^\]]+)\]:\s*\S+(?:\s+"([^"]*)")?\s*$')
# `[表示名][ラベル]` のラベル、または `[ラベル][]` のラベル。行の中で現れた順に拾う
_REFERENCE = re.compile(r"\]\[([^\]]+)\]|\[([^\]]+)\]\[\]")
_HASH = re.compile(r"^[0-9a-f]+$")


def _normalize(label):
    """ラベルの照合は、大文字小文字と連続する空白を区別しない（CommonMark）。"""
    return " ".join(label.split()).casefold()


def _identifier_of(title):
    """title が `"<内容ハッシュ> <識別子>"` の形なら識別子を、そうでなければ None を返す。"""
    if title is None:
        return None
    parts = title.split()
    if len(parts) == 2 and _HASH.match(parts[0]):
        return parts[1]
    return None


def definitions(lines):
    """文書全体のリンクの定義から、ラベル（正規化したもの）から識別子への対応を返す。

    識別子を持たない定義は含めない。同じラベルの定義が複数あるときは、先の定義を採る（CommonMark）。
    """
    result = {}
    in_fence = False
    for line in lines:
        if FENCE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = _DEFINITION.match(line.rstrip("\r\n"))
        if match is None:
            continue
        key = _normalize(match.group(1))
        identifier = _identifier_of(match.group(2))
        if key not in result and identifier is not None:
            result[key] = identifier
    return result


def referenced_identifiers(lines, start, end):
    """行の範囲 `[start, end)`（添字）で使われたリンクの参照先の識別子を、現れた順に重複なく返す。

    範囲の外の `lines` も、定義を引くために読む。範囲の中のコードブロックを正しく判定するため、
    文書の先頭からコードブロックの開閉を追う。
    """
    table = definitions(lines)
    found = []
    in_fence = False
    for index, line in enumerate(lines[:end]):
        if FENCE.match(line):
            in_fence = not in_fence
            continue
        if in_fence or index < start or _DEFINITION.match(line.rstrip("\r\n")):
            continue
        for match in _REFERENCE.finditer(line):
            label = match.group(1) or match.group(2)
            identifier = table.get(_normalize(label))
            if identifier is not None and identifier not in found:
                found.append(identifier)
    return found
