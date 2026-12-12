#!/usr/bin/env python3
"""Markdown 文書の見出しと節の範囲を求める共通部品。

複数の script が同じ見出しの判定を使うため、ここに置く（`review/append_result.py` の
重大度カタログの節の照合と、`doc_backend/locate_resolved_ids.py` の識別子の節の位置の特定）。
見出しの行末の文書検索の識別子の判定も、ここに 1 つだけ置く（参照の title の記入と、要件・設計・計画の
対応を求める処理も使う）。

- 見出しは ATX 形式（行頭の `#` 1〜6 個と空白）だけを数える
- コードブロック（```` ``` ```` / `~~~` で囲まれた範囲）の中の `#` 行は見出しとして数えない
- 節は、見出しの行から、次の同位以上の見出しの手前まで（小節を含む）
- 文書検索の識別子は、短い形式（`dl-` と 6 文字）と長い形式（`DLID-` と 12 文字）である。見出しの
  行末の識別子は、見出しの文字列の最後の、空白で区切られた語がこの形のもの

CLI を持たない。import して使う。
"""

import re
from dataclasses import dataclass

HEADING_LINE = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
FENCE = re.compile(r"^\s*(```|~~~)")
#: 文書検索の識別子（短い形式と長い形式）
IDENTIFIER = re.compile(r"dl-[0-9a-z]{6}|DLID-[0-9a-z]{12}")


@dataclass(frozen=True)
class Section:
    """1 つの節。`start` / `end` は行の配列の添字（`end` は含まない）。"""

    start: int
    end: int
    level: int
    text: str

    @property
    def start_line(self):
        """見出しの行番号（1 始まり）。"""
        return self.start + 1

    @property
    def end_line(self):
        """節の最後の行番号（1 始まり。その行を含む）。"""
        return self.end

    @property
    def identifier(self):
        """見出しの行末の文書検索の識別子。無ければ None。"""
        return heading_identifier(self.text)


def heading_identifier(text):
    """見出しの文字列の行末の文書検索の識別子を返す。無ければ None。"""
    words = text.split()
    if words and IDENTIFIER.fullmatch(words[-1]):
        return words[-1]
    return None


def strip_identifier(text):
    """見出しの文字列から、行末の文書検索の識別子を除いて返す。"""
    identifier = heading_identifier(text)
    if identifier is None:
        return text
    return text[: text.rstrip().rfind(identifier)].rstrip()


def sections(lines):
    """文書のすべての見出しについて、その節を文書の順に返す。

    `lines` は文書の行の配列（改行の有無は問わない）。`text` は見出しの `#` と前後の空白を
    除いた文字列である。
    """
    heads = []
    in_fence = False
    for index, line in enumerate(lines):
        if FENCE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        found = HEADING_LINE.match(line.rstrip("\r\n"))
        if found is not None:
            heads.append((index, len(found.group(1)), found.group(2)))

    result = []
    for position, (start, level, text) in enumerate(heads):
        end = len(lines)
        for next_start, next_level, _ in heads[position + 1 :]:
            if next_level <= level:
                end = next_start
                break
        result.append(Section(start=start, end=end, level=level, text=text))
    return result


def leaves(found):
    """節の並びから、子の見出しを持たない節だけを返す。"""
    return [
        section
        for position, section in enumerate(found)
        if not any(
            section.start < other.start < section.end for other in found[position + 1 :]
        )
    ]


def outermost(found):
    """節の並びから、先に現れた節の内側にある節を除いて返す。"""
    result = []
    covered_until = -1
    for section in found:
        if section.start < covered_until:
            continue
        result.append(section)
        covered_until = section.end
    return result
