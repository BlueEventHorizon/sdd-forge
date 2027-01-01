#!/usr/bin/env python3
"""レビュー対象の全件について、読む文書の一覧を返す。

`/forge:start-implement` のレビューが、対象の種別を判定し、種別ごとに読む文書を決めるために、
対象の全件を 1 回で渡して呼ぶ。
種別の宣言は `.doc_structure.yaml`（`resolve_doc_structure.py` の照合）から、種別ごとの文書の
対応は `docs/criteria/review_target_types.md`（共通の文書と §3 の各表）から読む。対応を
この script に持たない（置き場を 1 つに保つため）。

    resolve_review_docs.py <project_root> --paths <path> [<path> ...]

標準出力は JSON object で、次を持つ。

- `common`: 全 target 種別に共通の文書（絶対パス）
- `items`: 対象ごとの `path`（プロジェクトルートからの相対パス。ルート外は入力のまま）・`doc_type`
  （宣言の値。宣言に合わないときは null）・`kind`・`docs`（その種別で上乗せする文書）。`kind` は
  `plan` / `requirement` / `design`（`adr` は design とする）/ `undetermined`（`doc_type` が null で、
  ソースコードか否かをファイルから見分ける）/ `none`（`glossary` 等。共通の文書だけで見る）
- `conditional`: ファイルを読んで見分けた結果で上乗せする文書。`uxui`（requirement / design の対象が
  UI を扱う文書だったとき）と `code`（`undetermined` の対象がソースコードだったとき）。該当する対象が
  無い種別は持たない
- `read`: 必ず読む文書。`common` と、`items` の `docs` の和集合（重複なし、出現順）

終了コードは 0（完了）/ 1（区別のないエラー。`errors` を持つ）/ 2（引数を受理できない。
`argparse`）だけを返す。
"""

import argparse
import re
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(SCRIPTS_DIR.parent / "doc_structure"))

from review_common import emit, error  # noqa: E402
from resolve_doc_structure import (  # noqa: E402
    load_doc_structure,
    match_path,
    validate_doc_structure,
)

TARGET_TYPES = (
    SCRIPTS_DIR.parent.parent / "docs" / "criteria" / "review_target_types.md"
)

# 種別ごとの表で、文書を挙げる行の見出しセル
DOC_ROWS = ("レビュー観点", "内蔵規範")

LABEL = re.compile(r"\]\[([A-Za-z0-9_-]+)\]")
DEFINITION = re.compile(r"^\[([A-Za-z0-9_-]+)\]:\s*(\S+)", re.MULTILINE)
KIND_HEADING = re.compile(r"^### 3\.\d+ ([a-z]+)")


class ResolveError(Exception):
    """一覧を作れない。"""


def _labels(cell):
    return LABEL.findall(cell)


def parse_target_types(text, base_dir):
    """`review_target_types.md` から、共通の文書と、種別ごとの文書（絶対パス）を読む。"""
    definitions = {label: path for label, path in DEFINITION.findall(text)}

    def resolve(label):
        if label not in definitions:
            raise ResolveError(f"review_target_types.md に参照の定義が無い: [{label}]")
        path = (base_dir / definitions[label]).resolve()
        if not path.is_file():
            raise ResolveError(f"review_target_types.md が挙げる文書が無い: {path}")
        return str(path)

    common = []
    kinds = {}
    section = None  # None / "common" / 種別名
    for line in text.splitlines():
        if line.startswith("## "):
            section = "common" if line.startswith("## 2.") else None
            continue
        match = KIND_HEADING.match(line)
        if match:
            section = match.group(1)
            kinds.setdefault(section, [])
            continue
        if line.startswith("### "):
            section = None
            continue
        if section is None or not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if section == "common":
            docs = [resolve(label) for cell in cells for label in _labels(cell)]
            common.extend(docs)
        elif len(cells) >= 2 and cells[0] in DOC_ROWS:
            kinds[section].extend(resolve(label) for label in _labels(cells[1]))
    if not common:
        raise ResolveError("review_target_types.md から共通の文書を読めない")
    for kind in ("code", "requirement", "design", "plan", "uxui"):
        if not kinds.get(kind):
            raise ResolveError(f"review_target_types.md から {kind} の文書を読めない")
    return list(dict.fromkeys(common)), kinds


def kind_of(doc_type):
    """宣言の doc_type から、種別を返す（`adr` は design）。"""
    if doc_type == "plan":
        return "plan"
    if doc_type == "requirement":
        return "requirement"
    if doc_type in ("design", "adr"):
        return "design"
    if doc_type is None:
        return "undetermined"
    return "none"


def build(project_root, paths):
    text = TARGET_TYPES.read_text(encoding="utf-8")
    common, kinds = parse_target_types(text, TARGET_TYPES.parent)

    config, raw = load_doc_structure(project_root)
    validation = validate_doc_structure(config, raw)
    if not validation.get("valid"):
        raise ResolveError(f".doc_structure.yaml が不正: {validation['error']}")

    items = []
    read = list(common)
    for path in paths:
        rel, doc_type = match_path(config, "specs", path, project_root)
        kind = kind_of(doc_type)
        docs = [] if kind in ("undetermined", "none") else kinds[kind]
        items.append({"path": rel, "doc_type": doc_type, "kind": kind, "docs": docs})
        read.extend(docs)
    read = list(dict.fromkeys(read))

    conditional = {}
    if any(item["kind"] in ("requirement", "design") for item in items):
        conditional["uxui"] = [d for d in kinds["uxui"] if d not in read]
    if any(item["kind"] == "undetermined" for item in items):
        conditional["code"] = [d for d in kinds["code"] if d not in read]
    return {"common": common, "items": items, "conditional": conditional, "read": read}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("project_root")
    parser.add_argument("--paths", nargs="+", required=True)
    args = parser.parse_args(argv)

    root = Path(args.project_root).resolve()
    if not root.is_dir():
        return error(f"プロジェクトルートが実在しない: {args.project_root}")
    try:
        emit(build(str(root), args.paths))
    except (ResolveError, FileNotFoundError, OSError, KeyError) as exc:
        return error(str(exc))
    return 0


if __name__ == "__main__":
    sys.exit(main())
