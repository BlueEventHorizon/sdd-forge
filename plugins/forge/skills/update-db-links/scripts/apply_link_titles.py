#!/usr/bin/env python3
"""title の無いリンクの定義に、文書検索の参照検査が示した title を書き込む。

`/forge:update-db-links` のローカル操作入口。doc-link の参照検査（`check-links`）の明細ファイル
（`detail_path`）を読み、`category` が `link_without_dlid` の検出事項のうち、次をすべて満たすものだけを
書き換える。

- `kind` が `definition`（リファレンスリンクの定義の行）である
- `suggested_title` がある（title に書く値を、参照検査が決めている）
- 明細の行（`source_path` の `line`）が、明細の `target` を指すリンクの定義であり、title を持たない

書き換えるのは、その定義の行の末尾に `"{suggested_title}"` を足すことだけである。検出事項に
`current_anchor` があるときは、フラグメントが見出しの識別子を付ける前のアンカーのままなので、
フラグメントを `current_anchor` へ直す（参照検査の手順が、title と同じ書き直しで書くよう定めている）。

既にある title は書き換えない（title が DLID を持たないものを含む）。インラインリンク・パスの
不一致・アンカーの不一致・参照先が見つからないもの等は、判断が要るので書き換えず、件数を返す。

## 出力（標準出力の JSON）

0 のとき:

- `written`: 書き換えた定義の配列（`source_path`・`line`・`title`・`anchor_fixed`）
- `skipped`: 書き換えなかった `link_without_dlid` の配列（`source_path`・`line`・`reason`）
- `other_findings`: `link_without_dlid` 以外の検出事項の、`category` ごとの件数

1 のとき: `{"errors": [...]}`

## 終了コード

| code | 意味                                                                       |
| ---- | -------------------------------------------------------------------------- |
| 0    | 書き換えを終えた（書き換えが 0 件でも、書き換えなかったものがあっても 0）  |
| 1    | 区別のないエラー（明細を読めない・置き場の外・文書を読み書きできない 等）  |
| 2    | 引数を受理できない（`argparse`）                                           |
"""

import argparse
import collections
import json
import re
import sys
from pathlib import Path

DETAIL_PLACE = Path(".temp") / "doc-link" / "check-links"
TARGET_CATEGORY = "link_without_dlid"
DEFINITION_KIND = "definition"
# `[ラベル]: 対象` に、任意で ` "title"` が続く行
DEFINITION_LINE = re.compile(r'^(\[[^\]]+\]:[ \t]+)(\S+)([ \t]+"[^"]*")?[ \t]*$')


class ApplyError(Exception):
    """書き換えを続けられない。"""


def _load_findings(project_root, detail_path):
    place = (project_root / DETAIL_PLACE).resolve()
    resolved = detail_path.resolve()
    if resolved.parent != place:
        raise ApplyError(
            f"明細ファイルは {place} の直下にある必要があります: {detail_path}"
        )
    try:
        raw = json.loads(resolved.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ApplyError(
            f"明細ファイルを読めません: {detail_path}（{exc.strerror or exc!r}）"
        )
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ApplyError(
            f"明細ファイルが JSON として読めません: {detail_path}（{exc}）"
        )
    findings = raw.get("findings") if isinstance(raw, dict) else None
    if not isinstance(findings, list) or not all(isinstance(f, dict) for f in findings):
        raise ApplyError(f"明細ファイルに findings 配列がありません: {detail_path}")
    return findings


def _new_target(target, current_anchor):
    if not current_anchor:
        return target
    return target.split("#", 1)[0] + "#" + current_anchor


def _plan(finding):
    """書き換えられるなら None、書き換えないなら理由を返す。"""
    if finding.get("kind") != DEFINITION_KIND:
        return "リファレンスリンクの定義ではない（インラインリンクは定義へ書き換える判断が要る）"
    if not finding.get("suggested_title"):
        reason = finding.get("suggested_title_unavailable_reason") or "不明"
        return f"title に書く値が示されていない（{reason}）"
    if not isinstance(finding.get("source_path"), str) or not isinstance(
        finding.get("line"), int
    ):
        return "明細に参照元のパスと行が無い"
    return None


def apply_titles(project_root, findings):
    """`(結果, errors)` を返す。文書は、すべての書き換えを決めてから書く。"""
    written, skipped = [], []
    other = collections.Counter()
    edits = collections.defaultdict(dict)  # path -> {行の添字: 新しい行}
    texts = {}

    for finding in findings:
        category = finding.get("category")
        if category != TARGET_CATEGORY:
            other[str(category)] += 1
            continue
        reason = _plan(finding)
        source, line = finding.get("source_path"), finding.get("line")
        if reason:
            skipped.append({"source_path": source, "line": line, "reason": reason})
            continue
        path = (project_root / source).resolve()
        if project_root not in path.parents:
            skipped.append(
                {
                    "source_path": source,
                    "line": line,
                    "reason": "参照元がプロジェクトの外にある",
                }
            )
            continue
        if path not in texts:
            try:
                texts[path] = path.read_text(encoding="utf-8").split("\n")
            except (OSError, UnicodeDecodeError) as exc:
                raise ApplyError(f"参照元を読めません: {source}（{exc}）")
        lines = texts[path]
        index = line - 1
        current = edits[path].get(
            index, lines[index] if 0 <= index < len(lines) else None
        )
        match = DEFINITION_LINE.match(current) if current is not None else None
        if match is None:
            skipped.append(
                {
                    "source_path": source,
                    "line": line,
                    "reason": "明細の行がリンクの定義ではない",
                }
            )
            continue
        if match.group(3):
            skipped.append(
                {
                    "source_path": source,
                    "line": line,
                    "reason": "既に title がある（書き換えない）",
                }
            )
            continue
        if match.group(2) != finding.get("target"):
            skipped.append(
                {
                    "source_path": source,
                    "line": line,
                    "reason": "明細の行の対象が、明細の target と一致しない",
                }
            )
            continue
        target = _new_target(match.group(2), finding.get("current_anchor"))
        title = finding["suggested_title"].replace('"', "")
        edits[path][index] = f'{match.group(1)}{target} "{title}"'
        written.append(
            {
                "source_path": source,
                "line": line,
                "title": title,
                "anchor_fixed": target != match.group(2),
            }
        )

    for path, changes in edits.items():
        lines = texts[path]
        for index, new_line in changes.items():
            lines[index] = new_line
        try:
            path.write_text("\n".join(lines), encoding="utf-8")
        except OSError as exc:
            raise ApplyError(f"参照元を書けません: {path}（{exc.strerror or exc!r}）")

    return {
        "written": written,
        "skipped": skipped,
        "other_findings": dict(sorted(other.items())),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="title の無いリンクの定義に、参照検査が示した title を書く"
    )
    parser.add_argument("--project-root", required=True)
    parser.add_argument(
        "--detail", required=True, help="参照検査が返した明細ファイル（detail_path）"
    )
    args = parser.parse_args(argv)
    project_root = Path(args.project_root).resolve()
    try:
        result = apply_titles(
            project_root, _load_findings(project_root, Path(args.detail))
        )
    except ApplyError as exc:
        print(json.dumps({"errors": [str(exc)]}, ensure_ascii=False))
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
