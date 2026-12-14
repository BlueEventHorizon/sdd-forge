#!/usr/bin/env python3
"""文書検索のための識別子の解決結果に、文書の中の位置（行の範囲）を付けて置く CLI。

`/forge:resolve-db-ids` が使う。doc-link の DLID 解決（`doc-link:resolve-dlid`）の結果を、
AI が `Write` でそのまま入力ファイルに書き、本 CLI に渡す。本 CLI は、解決済みの識別子ごとに、
記録されたパスの文書を読んで位置を確かめ、行の範囲を付けた結果を置き場に書いて、そのパスを返す。
解決結果を検査するのは本 CLI だけである。結果を読む側（`start-implement` の
`collect_required_reading.py` 等）は、もう一度は検査しない。

位置の確かめ方:

- 節（`kind` が `section`）: 文書の見出しのうち、`#` と前後の空白を除いた文字列が `heading` と
  完全に一致するものが、ちょうど 1 つあること。範囲は、その見出しの行から、次の同位以上の
  見出しの手前まで（コードブロックの中の `#` 行は見出しとして数えない）
- 文書（`kind` が `document`）: 文書を読めること。範囲は 1 行目から最終行まで

解決されていない識別子（`status` が `resolved` でない）は、補わずにそのまま結果に載せる。
別の場所を探さない。

## 入力

`--input` に、`doc-link:resolve-dlid` の標準出力の JSON（`{"results": [...]}`）を
そのまま書いたファイルを渡す。ファイルは `<project-root>/.temp/forge/resolve-db-ids/` の下に
置く。本 CLI は、読み終えたら入力ファイルを削除する（終了コード 0 のときだけ）。

## 出力

結果は `<project-root>/.temp/forge/resolve-db-ids/located-<16 進 32 桁>.json` に書く。

```json
{
  "items": [
    {
      "dlid": "<識別子>",
      "status": "resolved | not_at_recorded_path | no_record",
      "kind": "section | document | null",
      "path": "<プロジェクトルート相対のパス | null>",
      "heading": "<見出しの文字列 | null>",
      "located": true,
      "start_line": 1,
      "end_line": 10,
      "recorded_paths": []
    }
  ],
  "problems": ["<自然文>"]
}
```

- `items` は入力の順。行番号は 1 始まりで、`end_line` の行を含む
- `located` は、`status` が `resolved` で、位置を確かめられたときだけ `true`。`false` のとき
  `start_line` / `end_line` は `null`
- `recorded_paths` は、`not_at_recorded_path` のときに doc-link が返した記録上のパス（現在の
  実体パスではない）。それ以外は空配列
- `problems` は、解決されていない識別子と、位置を確かめられなかった識別子を自然文にしたもの

標準出力には、結果のファイルの絶対パスと、要約を返す。

```json
{"path": "<絶対パス>", "all_located": true, "problems": []}
```

## 終了コード

| code | 意味                                                                         |
| ---- | ---------------------------------------------------------------------------- |
| 0    | 結果を書いた（解決されていない・位置を確かめられない識別子があっても 0）     |
| 1    | 区別のないエラー（入力を読めない・形が不正・置き場の外・結果を書けない 等）  |
| 2    | 引数を受理できない（`argparse`）                                             |

## 依存

Python 標準ライブラリのみ。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import markdown_sections  # noqa: E402

PLACE = Path(".temp") / "forge" / "resolve-db-ids"
STATUS_RESOLVED = "resolved"
STATUSES = (STATUS_RESOLVED, "not_at_recorded_path", "no_record")
KIND_SECTION = "section"
KIND_DOCUMENT = "document"


class InputError(Exception):
    """入力を受理できない。"""


def place_dir(project_root: Path) -> Path:
    return (project_root / PLACE).resolve()


def _check_input_location(project_root: Path, input_path: Path) -> Path:
    resolved = input_path.resolve()
    place = place_dir(project_root)
    if resolved.parent != place:
        raise InputError(f"入力ファイルは {place} の直下に置いてください: {input_path}")
    return resolved


def _load_results(input_path: Path) -> list:
    try:
        raw = json.loads(input_path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise InputError(
            f"入力ファイルを読めません: {input_path}（{exc.strerror or exc!r}）"
        )
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise InputError(f"入力ファイルが JSON として読めません: {input_path}（{exc}）")
    if not isinstance(raw, dict) or not isinstance(raw.get("results"), list):
        raise InputError(
            "入力は results 配列を持つ JSON オブジェクトである必要があります"
        )
    errors = []
    for index, entry in enumerate(raw["results"]):
        label = f"results[{index}]"
        if not isinstance(entry, dict):
            errors.append(f"{label} がオブジェクトではありません")
            continue
        if not isinstance(entry.get("dlid"), str) or not entry["dlid"].strip():
            errors.append(f"{label}.dlid が空でない文字列ではありません")
        if entry.get("status") not in STATUSES:
            errors.append(f"{label}.status が {list(STATUSES)} のいずれでもありません")
            continue
        if entry["status"] == STATUS_RESOLVED:
            if entry.get("kind") not in (KIND_SECTION, KIND_DOCUMENT):
                errors.append(
                    f"{label}.kind が section / document のいずれでもありません"
                )
            if not isinstance(entry.get("path"), str) or not entry["path"].strip():
                errors.append(f"{label}.path が空でない文字列ではありません")
            if entry.get("kind") == KIND_SECTION and (
                not isinstance(entry.get("heading"), str)
                or not entry["heading"].strip()
            ):
                errors.append(f"{label}.heading が空でない文字列ではありません")
    if errors:
        raise InputError("入力の形が不正です: " + " / ".join(errors))
    return raw["results"]


def _relative_inside(project_root: Path, path_text: str) -> str | None:
    """プロジェクトルート相対のパスにする。ルートの外を指すときは None。"""
    path = Path(path_text)
    absolute = path if path.is_absolute() else project_root / path
    relative = os.path.relpath(absolute, project_root)
    if relative == os.pardir or relative.startswith(os.pardir + os.sep):
        return None
    return Path(relative).as_posix()


def _locate(project_root: Path, entry: dict) -> tuple[dict, str | None]:
    """解決済みの 1 件の位置を確かめる。`(item, problem | None)` を返す。"""
    dlid = entry["dlid"]
    kind = entry["kind"]
    heading = entry.get("heading") if kind == KIND_SECTION else None
    item = {
        "dlid": dlid,
        "status": STATUS_RESOLVED,
        "kind": kind,
        "path": entry["path"],
        "heading": heading,
        "located": False,
        "start_line": None,
        "end_line": None,
        "recorded_paths": [],
    }
    path = _relative_inside(project_root, entry["path"])
    if path is None:
        return (
            item,
            f"{dlid}: 記録されたパスがプロジェクトの外を指しています: {entry['path']}",
        )
    item["path"] = path
    try:
        lines = (project_root / path).read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        return item, f"{dlid}: 文書を読めません: {path}（{exc.strerror or exc!r}）"
    except UnicodeDecodeError as exc:
        return item, f"{dlid}: 文書を UTF-8 として読めません: {path}（{exc}）"

    if kind == KIND_DOCUMENT:
        item.update(located=True, start_line=1, end_line=len(lines))
        return item, None

    found = [s for s in markdown_sections.sections(lines) if s.text == heading]
    if not found:
        return item, f"{dlid}: 見出し「{heading}」が文書 {path} にありません"
    if len(found) > 1:
        line_numbers = [s.start_line for s in found]
        return (
            item,
            f"{dlid}: 見出し「{heading}」が文書 {path} に複数あります（{line_numbers} 行目）",
        )
    section = found[0]
    item.update(located=True, start_line=section.start_line, end_line=section.end_line)
    return item, None


def _unresolved_item(entry: dict) -> tuple[dict, str]:
    dlid = entry["dlid"]
    recorded = entry.get("recorded_paths")
    recorded = (
        [p for p in recorded if isinstance(p, str)]
        if isinstance(recorded, list)
        else []
    )
    item = {
        "dlid": dlid,
        "status": entry["status"],
        "kind": entry.get("kind")
        if entry.get("kind") in (KIND_SECTION, KIND_DOCUMENT)
        else None,
        "path": None,
        "heading": None,
        "located": False,
        "start_line": None,
        "end_line": None,
        "recorded_paths": recorded,
    }
    if entry["status"] == "no_record":
        return item, f"{dlid}: 記録がありません"
    return item, f"{dlid}: 記録されたパスにありません（記録上のパス: {recorded}）"


def locate(project_root: Path, results: list) -> dict:
    items = []
    problems = []
    for entry in results:
        if entry["status"] == STATUS_RESOLVED:
            item, problem = _locate(project_root, entry)
        else:
            item, problem = _unresolved_item(entry)
        items.append(item)
        if problem:
            problems.append(problem)
    return {"items": items, "problems": problems}


def _publish(project_root: Path, located: dict) -> Path:
    place = place_dir(project_root)
    place.mkdir(parents=True, exist_ok=True)
    name = f"located-{uuid.uuid4().hex}"
    draft = place / f"{name}.json.draft"
    final = place / f"{name}.json"
    draft.write_text(
        json.dumps(located, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    os.replace(draft, final)
    return final


def _emit(payload: dict) -> None:
    print(json.dumps(payload, ensure_ascii=False))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="DLID の解決結果に行の範囲を付けて置き場に書く"
    )
    parser.add_argument("--project-root", required=True)
    parser.add_argument("--input", required=True)
    args = parser.parse_args(argv)

    project_root = Path(args.project_root).resolve()
    try:
        input_path = _check_input_location(project_root, Path(args.input))
        results = _load_results(input_path)
        located = locate(project_root, results)
        output = _publish(project_root, located)
    except InputError as exc:
        _emit({"errors": [str(exc)]})
        return 1
    except OSError as exc:
        _emit({"errors": [f"結果を書けません（{exc.strerror or exc!r}）"]})
        return 1

    input_path.unlink(missing_ok=True)
    _emit(
        {
            "path": str(output),
            "all_located": all(item["located"] for item in located["items"]),
            "problems": located["problems"],
        }
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
