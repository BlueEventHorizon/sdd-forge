#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""reviewer と evaluator の定義へ、全 target 種別に共通の規範を、原本から生成して埋め込む。

共通の規範を読むかどうかを、agent の判断に任せない。定義が起動時の文脈に持つので、読み飛ばせない。
共通の文書の一覧は `plugins/forge/docs/criteria/review_target_types.md` の §2 が持つ（この script に
持たない）。埋め込む本文は原本から機械的に作る（frontmatter と、文書検索のための識別子を除く）。
写しを直接編集しない。原本を直して、この script で作り直す。

埋め込み先は、定義の中の次の 2 つのマーカーの間である。マーカーが無い定義は、何も書かずにエラーで終える。

    <!-- BEGIN GENERATED: common-norms -->
    <!-- END GENERATED: common-norms -->

使い方:
    embed_agent_norms.py            定義へ書く
    embed_agent_norms.py --check    書かずに、定義の写しが原本からの生成結果と一致するかを返す

終了コードは 0（完了）/ 1（区別のないエラー）/ 2（引数を受理できない）だけを返す。
`--check` で不一致のときは 0 で終え、標準出力の JSON の `up_to_date` を false にする。
"""

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
PLUGIN_ROOT = REPO_ROOT / "plugins" / "forge"
DOCS_DIR = PLUGIN_ROOT / "docs"
AGENTS = ("reviewer.md", "evaluator.md")

BEGIN = "<!-- BEGIN GENERATED: common-norms -->"
END = "<!-- END GENERATED: common-norms -->"
BLOCK = re.compile(re.escape(BEGIN) + r".*?" + re.escape(END), re.DOTALL)

# 文書検索のための識別子（見出しの行末・参照の title）。写しには持ち込まない。見出しの行末には、
# 素の識別子のほかに、識別子だけを持つ HTML コメント（`<!-- dl-xxxxxx -->`。直後に空白なしで付く形を含む）がある
IDENTIFIER = re.compile(
    r" (?:DLID-[a-z0-9]+|dl-[0-9a-z]{6}\b)"
    r"|[ \t]*<!--[ \t]*(?:DLID-[a-z0-9]+|dl-[0-9a-z]{6})[ \t]*-->"
)
FRONTMATTER = re.compile(r"\A---\n.*?\n---\n", re.DOTALL)
TITLE = re.compile(r"^# (.+)$", re.MULTILINE)
FENCE = re.compile(r"^(`{3,})", re.MULTILINE)


class EmbedError(Exception):
    """写しを生成できない。"""


def _load_resolver():
    """共通の文書の一覧を読む関数を、review の一覧 script から得る（対応表を二重に持たない）。"""
    path = PLUGIN_ROOT / "scripts" / "review" / "resolve_review_docs.py"
    spec = importlib.util.spec_from_file_location("resolve_review_docs", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def common_documents():
    """全 target 種別に共通の文書（絶対パス）を、`review_target_types.md` から読む。"""
    resolver = _load_resolver()
    text = resolver.TARGET_TYPES.read_text(encoding="utf-8")
    try:
        common, _ = resolver.parse_target_types(text, resolver.TARGET_TYPES.parent)
    except resolver.ResolveError as exc:
        raise EmbedError(str(exc)) from None
    return [Path(p) for p in common]


def _fence(text):
    longest = max((len(m.group(1)) for m in FENCE.finditer(text)), default=0)
    # dprint は、内側に fence の無い写しの fence を 3 個に正規化する。生成の結果をその形に合わせ、
    # dprint fmt の前後で写しが変わらないようにする
    return "`" * (3 if longest == 0 else longest + 1)


def render_document(path):
    """文書 1 件の写しを返す。同じ原本からは常に同じ本文になる。"""
    raw = path.read_text(encoding="utf-8")
    body = IDENTIFIER.sub("", FRONTMATTER.sub("", raw, count=1)).strip("\n")
    match = TITLE.search(body)
    if not match:
        raise EmbedError(f"見出し（# の行）が無い: {path}")
    rel = path.relative_to(PLUGIN_ROOT).as_posix()
    fence = _fence(body)
    return "\n".join(
        [
            f"### {match.group(1).strip()}",
            "",
            f"原本: `${{CLAUDE_PLUGIN_ROOT}}/{rel}`",
            "",
            f"{fence}text",
            body,
            fence,
        ]
    )


def render_block(documents):
    parts = [
        BEGIN,
        "",
        "以下は原本から生成した写しである。直接編集しない。内容は、このファイルの外にある原本と同じである（原本を読み直さない）。",
        "",
    ]
    for path in documents:
        parts.append(render_document(path))
        parts.append("")
    parts.append(END)
    return "\n".join(parts)


def embed(text, block, name):
    """定義の本文のマーカーの間を `block` に置き換えた本文を返す。マーカーが 1 組でなければ EmbedError。"""
    if text.count(BEGIN) != 1 or text.count(END) != 1:
        raise EmbedError(
            f"{name} に、生成区間のマーカー（{BEGIN} と {END}）が 1 組だけ無い"
        )
    replaced, count = BLOCK.subn(lambda _: block, text)
    if count != 1:
        raise EmbedError(f"{name} の生成区間のマーカーが、この順に並んでいない")
    return replaced


def build(agents_dir=PLUGIN_ROOT / "agents"):
    """定義ごとの、生成後の本文を返す（書かない）。"""
    block = render_block(common_documents())
    result = {}
    for name in AGENTS:
        path = agents_dir / name
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            raise EmbedError(f"定義を読めない: {path}: {exc}") from None
        result[path] = embed(text, block, name)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--check",
        action="store_true",
        help="書かずに、定義の写しが原本からの生成結果と一致するかを返す",
    )
    args = parser.parse_args(argv)

    try:
        generated = build()
        outputs = sorted(p.relative_to(REPO_ROOT).as_posix() for p in generated)
        if args.check:
            stale = sorted(
                p.relative_to(REPO_ROOT).as_posix()
                for p, text in generated.items()
                if p.read_text(encoding="utf-8") != text
            )
            result = {"outputs": outputs, "up_to_date": not stale, "stale": stale}
        else:
            for path, text in generated.items():
                path.write_text(text, encoding="utf-8")
            result = {"outputs": outputs}
    except (EmbedError, OSError) as exc:
        print(json.dumps({"errors": [str(exc)]}, ensure_ascii=False))
        return 1

    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
