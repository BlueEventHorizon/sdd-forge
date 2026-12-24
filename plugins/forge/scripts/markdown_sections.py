#!/usr/bin/env python3
"""Markdown 文書の見出しと節の範囲を求める共通部品。

複数の script が同じ見出しの判定を使うため、ここに置く（`review/append_result.py` の
重大度カタログの節の照合と、`doc_backend/locate_resolved_ids.py` の識別子の節の位置の特定）。
見出しの行末の文書検索の識別子の判定も、ここに 1 つだけ置く（参照の title の記入と、要件・設計・計画の
対応を求める処理も使う）。本文に直接書かれた識別子（直書き）の判定も、ここに 1 つだけ置く（要件・設計・計画の
対応を求める処理と、実装の必読の収集が使う）。

- 見出しは ATX 形式（0〜3 個の先頭スペース、`#` 1〜6 個、空白）だけを数える
- コードブロック（```` ``` ```` / `~~~` で囲まれた範囲）の中の `#` 行は見出しとして数えない
- 節は、見出しの行から、次の同位以上の見出しの手前まで（小節を含む）
- 文書検索の識別子は、短い形式（`dl-` と 6 文字）と長い形式（`DLID-` と 12 文字）である。見出しの
  行末の識別子は、識別子だけを持つ HTML コメント（`<!-- dl-xxxxxx -->`。見出しの文字列の直後に空白なしで
  付く形も、空白を挟む形も含む）か、見出しの文字列の最後の、空白で区切られた語がこの形のもの（素の識別子）
- 直書きは、本文に書かれた識別子である。次は直書きとして数えない: 見出しの行（行末の識別子はその節自身のもの）、
  frontmatter（文書の識別子）、リファレンスリンクの定義の行（title の識別子）、リファレンスリンクのラベル
  （`[表示名][識別子]` など。リンクは参照であり、直書きではない）、コードブロックの中

CLI を持たない。import して使う。
"""

import re
from dataclasses import dataclass

HEADING_LINE = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.*?)\s*$")
FENCE = re.compile(r"^\s*(```|~~~)")
#: 文書検索の識別子（短い形式と長い形式）
IDENTIFIER = re.compile(r"dl-[0-9a-z]{6}|DLID-[0-9a-z]{12}")
#: 見出しの行末の、識別子だけを持つ HTML コメント（`見出し<!-- dl-xxxxxx -->`・`見出し <!-- dl-xxxxxx -->`）
COMMENT_IDENTIFIER = re.compile(r"\s*<!--\s*(" + IDENTIFIER.pattern + r")\s*-->\s*$")
#: リファレンスリンクの定義の行
DEFINITION_LINE = re.compile(r"^\s{0,3}\[[^\]]+\]:\s")
#: リファレンスリンクのラベルの中の識別子（`[表示名][識別子]`・`[識別子][]`・`[識別子]`）
LINK_LABEL = re.compile(r"\[(?:" + IDENTIFIER.pattern + r")\]")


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
    """見出しの文字列の行末の文書検索の識別子を返す。無ければ None。

    コメントの形（`<!-- dl-xxxxxx -->`）を先に見て、無ければ素の識別子（行末の語）を見る。
    """
    commented = COMMENT_IDENTIFIER.search(text)
    if commented is not None:
        return commented.group(1)
    words = text.split()
    if words and IDENTIFIER.fullmatch(words[-1]):
        return words[-1]
    return None


def strip_identifier(text):
    """見出しの文字列から、行末の文書検索の識別子（コメントの形を含む）を除いて返す。"""
    commented = COMMENT_IDENTIFIER.search(text)
    if commented is not None:
        return text[: commented.start()].rstrip()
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


def frontmatter_end(lines):
    """frontmatter の次の行の添字を返す。frontmatter が無ければ 0。"""
    if lines and lines[0].strip() == "---":
        for index in range(1, len(lines)):
            if lines[index].strip() == "---":
                return index + 1
    return 0


def direct_identifiers(lines, start=0, end=None):
    """行の範囲 `[start, end)`（添字）の直書きを `(識別子, 添字)` の並びで、現れた順に返す。

    範囲の中のコードブロックを正しく判定するため、文書の先頭からコードブロックの開閉を追う。
    """
    end = len(lines) if end is None else end
    heading_lines = {section.start for section in sections(lines)}
    result = []
    in_fence = False
    for index in range(min(end, len(lines))):
        line = lines[index]
        if FENCE.match(line):
            in_fence = not in_fence
            continue
        if (
            in_fence
            or index < max(start, frontmatter_end(lines))
            or index in heading_lines
            or DEFINITION_LINE.match(line)
        ):
            continue
        for identifier in IDENTIFIER.findall(LINK_LABEL.sub("", line)):
            result.append((identifier, index))
    return result
