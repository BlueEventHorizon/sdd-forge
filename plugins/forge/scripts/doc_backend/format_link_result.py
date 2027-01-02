#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""doc-link の検索結果を、query wrapper の出力形式へ整える CLI。

doc-link の検索は、文書ごとに、文書 ID・記録されたパス・関連の強さ・関連理由・
関連するセクション（セクション ID と見出し）を返す。query wrapper は、文書とセクションを
DLID（文書 ID・セクション ID）だけで返す。パスは返さない。読む側は、DLID を
`/doc-link:read-sections --paths-only` に渡して、読む時点の文書のパスと行の範囲を得て、元の文書の
その範囲を読む。

本 CLI は、現在の作業ツリーに実在しないパスの文書を除き
（REQ-014「検索結果に含める文書」DLID-6096zax3y0yw）、
`Related documents:` を先頭とする出力形式を決定論的に構築する。SKILL は検索結果を
標準入力で渡すだけで、形式を組み立てない。関連の強さ・セクションは、
doc-link が返した値のまま運ぶ。関連理由は、連続する空白（改行を含む）を 1 つの空白に
まとめて 1 行にし、それ以外は変えない。絞らない・並べ替えない。

## 入力

標準入力に、doc-link の検索結果の `documents` を、返された値のまま持つ JSON を渡す。

```json
{
  "documents": [
    {
      "doc_link_id": "<文書 ID>",
      "recorded_path": "<プロジェクトルートからの相対パス>",
      "relevance": "yes | maybe",
      "reason": "<関連理由>",
      "sections": [{"section_id": "<セクション ID>", "heading": "<見出し>"}]
    }
  ]
}
```

- `documents` が空配列のときは、検索結果が 0 件だった場合である
- `recorded_path` は、文書の実在を確かめるためだけに使う。出力には載せない
- `reason` と `sections` は省略できる。`sections` の省略と空配列は、doc-link がセクションを
  返さなかったことを表す

## 出力（標準出力の JSON）

| field            | 内容                                                                  |
| ---------------- | --------------------------------------------------------------------- |
| `result`         | `Related documents:` 形式の文字列                                     |
| `documents`      | 実在する文書ごとの `doc_link_id`・`relevance`・`reason`・`sections`   |
| `excluded_count` | 実在しないために除いた文書の件数                                      |
| `notices`        | 利用者へ伝える通知（除いた文書があるときの件数など）                  |

失敗したときは `{"errors": [...]}` だけを返す。

## 終了コード

| code | 意味                                                          |
| ---- | ------------------------------------------------------------- |
| 0    | 完了した                                                      |
| 1    | 区別のないエラー（標準入力を JSON として読めない・形が不正）  |
| 2    | 引数を受理できない（`argparse`）                              |

## 依存

Python 標準ライブラリのみ。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

#: 検索結果のヘッダ（query wrapper の出力契約）
RELATED_DOCUMENTS_HEADER = "Related documents:"

#: doc-link がセクションを返さなかった文書に示す文言
NO_SECTIONS = "（セクションの指定なし）"

RELEVANCES = ("yes", "maybe")


class InputError(Exception):
    """入力を受理できない。"""


def _is_text(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _check_sections(label, value, errors) -> list:
    """`sections` の形を確かめ、`section_id` と `heading` だけを持つ配列を返す。"""
    if value is None:
        return []
    if not isinstance(value, list):
        errors.append(f"{label}.sections が配列ではありません")
        return []
    sections = []
    for index, section in enumerate(value):
        section_label = f"{label}.sections[{index}]"
        if not isinstance(section, dict):
            errors.append(f"{section_label} がオブジェクトではありません")
            continue
        if not _is_text(section.get("section_id")):
            errors.append(f"{section_label}.section_id が空でない文字列ではありません")
            continue
        if not _is_text(section.get("heading")):
            errors.append(f"{section_label}.heading が空でない文字列ではありません")
            continue
        sections.append(
            {"section_id": section["section_id"], "heading": section["heading"]}
        )
    return sections


def load_documents(text) -> list:
    """標準入力の文字列から、検索結果の文書の配列を取り出す。"""
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        raise InputError(f"標準入力が JSON として読めません（{exc}）")
    if not isinstance(raw, dict) or not isinstance(raw.get("documents"), list):
        raise InputError(
            "入力は documents 配列を持つ JSON オブジェクトである必要があります"
        )
    errors = []
    documents = []
    for index, entry in enumerate(raw["documents"]):
        label = f"documents[{index}]"
        if not isinstance(entry, dict):
            errors.append(f"{label} がオブジェクトではありません")
            continue
        if not _is_text(entry.get("recorded_path")):
            errors.append(f"{label}.recorded_path が空でない文字列ではありません")
        if not _is_text(entry.get("doc_link_id")):
            errors.append(f"{label}.doc_link_id が空でない文字列ではありません")
        if entry.get("relevance") not in RELEVANCES:
            errors.append(
                f"{label}.relevance が {list(RELEVANCES)} のいずれでもありません"
            )
        reason = entry.get("reason")
        if reason is not None and not isinstance(reason, str):
            errors.append(f"{label}.reason が文字列ではありません")
            reason = None
        sections = _check_sections(label, entry.get("sections"), errors)
        documents.append(
            {
                "recorded_path": entry.get("recorded_path"),
                "doc_link_id": entry.get("doc_link_id"),
                "relevance": entry.get("relevance"),
                "reason": " ".join(reason.split()) if reason else "",
                "sections": sections,
            }
        )
    if errors:
        raise InputError("入力の形が不正です: " + " / ".join(errors))
    return documents


def exists_within_root(path_text, project_root) -> bool:
    """path が現在の worktree 内に実在するか判定する（REQ-014 DLID-6096zax3y0yw）。

    索引は doc-link 側の状態であり、応答の path は信頼境界の外にある。
    絶対パス・`../` を経由するパス・symlink 解決で root の外へ出るパスは、
    実在していても「現在の worktree に存在する文書」ではないため除外する。
    """
    candidate = Path(str(path_text))
    if candidate.is_absolute():
        return False
    root = Path(project_root).resolve()
    try:
        resolved = (root / candidate).resolve()
    except OSError:
        return False
    if root not in resolved.parents:
        # root 自身（`.`）も文書ではないため除外する
        return False
    return resolved.exists()


def build_related_documents(documents) -> str:
    """`Related documents:` 文字列を決定論的に構築する。

    文書ごとに、文書 ID・関連の強さ・関連理由を 1 行で示し、続けて関連するセクションを
    セクション ID と見出しで並べる。セクションが返らなかった文書には、その旨を示す。
    パスは載せない。0 件は空のヘッダのみ。
    """
    documents = list(documents)
    if not documents:
        return RELATED_DOCUMENTS_HEADER + "\n"
    lines = []
    for document in documents:
        head = f"- {document['doc_link_id']} [{document['relevance']}]"
        lines.append(f"{head} {document['reason']}" if document["reason"] else head)
        if not document["sections"]:
            lines.append(f"  - {NO_SECTIONS}")
        for section in document["sections"]:
            lines.append(f"  - {section['section_id']} {section['heading']}")
    return RELATED_DOCUMENTS_HEADER + "\n\n" + "\n".join(lines) + "\n"


def run(documents, project_root) -> dict:
    """実在しないパスの文書を除き、出力形式と通知を組み立てる。"""
    existing = [
        {key: value for key, value in document.items() if key != "recorded_path"}
        for document in documents
        if exists_within_root(document["recorded_path"], project_root)
    ]
    excluded_count = len(documents) - len(existing)
    notices = []
    if excluded_count:
        notices.append(
            f"実在しないパスの文書 {excluded_count} 件を検索結果から除外しました"
        )
    return {
        "result": build_related_documents(existing),
        "documents": existing,
        "excluded_count": excluded_count,
        "notices": notices,
    }


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="doc-link の検索結果（標準入力の JSON）を query wrapper の出力形式へ整える"
    )
    parser.add_argument(
        "--project-root",
        default=None,
        help="プロジェクトルートのパス（省略時: カレントディレクトリ）",
    )
    return parser.parse_args(argv)


def _emit(payload) -> None:
    print(json.dumps(payload, indent=2, ensure_ascii=False))


def main(argv=None, stdin=None) -> int:
    args = parse_args(argv)
    project_root = Path(args.project_root) if args.project_root else Path.cwd()
    try:
        documents = load_documents((stdin or sys.stdin).read())
    except InputError as exc:
        _emit({"errors": [str(exc)]})
        return 1
    _emit(run(documents, project_root))
    return 0


if __name__ == "__main__":
    sys.exit(main())
