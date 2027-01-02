#!/usr/bin/env python3
"""設計書の直書きを充足の宣言へ移すための CLI。`/forge:migrate-satisfies` だけが使う。

直書きは、設計書の本文にそのまま書かれた、要件の節の識別子である。本 CLI は、直書きから、宣言に書く
対応を求め（`requests`）、宣言に移ったことを確かめた直書きを本文から除く（`remove`）。宣言を書くのは
doc-link であり、本 CLI は書かない（DES-102「移行の script」）。

見出し・宣言・直書きの位置は、doc-link が返した 2 つの結果ファイルから得る。識別子の書式は解釈せず、
結果が示す行の中で、示された識別子の文字列だけを探す。

## 使い方

`requests` と `remove` は、次の引数を受け取る。`requests` は `--output` も要る。

    (--feature <feature> | --all) --documents-file <trace_links.py documents が書いたファイル>
    --satisfies <check-satisfies の detail_path> --sections <list-sections の detail_path>
    [--project-root <パス>]

`--feature` は、その feature の設計書だけを対象にする。配置から feature が分からない設計書は、`--all` だけが
扱う。文書を書き換えた後は、`documents` から呼び直した結果を渡す。

## requests の出力（終了コード 0）

- `requests_file`: `--output` に書いた、doc-link の `update-satisfies --requests-file` に渡す JSON 配列。
  要素は `{"section", "unconfirmed": [...]}` で、今の宣言の並びの後ろへ、無いものだけを足した並びの全体を
  持つ。足すものの無い節は入れない
- `moved`: 足した対応の数。0 のとき、ファイルの配列は空である

文書は変えない。

## remove の出力（終了コード 0）

- `removed`: 本文から消した直書きの数
- `to_rewrite`: 自動では消さず、文を直す必要のある直書き。`{"path", "line", "dlid"}` の配列で、`line` は、
  消した後の文書の行番号である
- `not_moved`: それを含む節の宣言に無い直書き（同じ形）。これが 1 件でもある設計書は、変えていない

消すのは、全角の括弧の中が識別子と区切り（`・`・`、`）だけのときの括弧と、識別子と区切りだけの行である。

どちらも、終えたら `--documents-file` と 2 つの結果ファイルを消す。

## エラー（終了コード 1）

`{"status": "error", "errors": [自然文, ...]}` を返す。渡されたファイルは消さない。次のときは、何も作らず、
文書も変えない。

- 渡されたファイルを読めない、または対象の文書が結果に揃っていない
- 充足の宣言に誤りがある
- `requests` で、対象の設計書に、要件定義書の節でない直書きか、識別子のある節の外にある直書きがある
- `remove` で、結果が示す行に直書きが無い（調べた後に文書が変わっている）

`remove` の書き込みが途中で失敗したときは、書き終えた設計書を `errors` に示す。

## 終了コード

| code | 意味                             |
| ---- | -------------------------------- |
| 0    | 完了した                         |
| 1    | 区別のないエラー                 |
| 2    | 引数を受理できない（`argparse`） |
"""

import argparse
import json
import os
import re
import stat
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts" / "plan"))
from trace_links import (  # noqa: E402
    DESIGN,
    DOCUMENTS_SHAPE,
    ID_OR_NONE,
    REQUIREMENT,
    SATISFIES_SHAPE,
    SECTIONS_SHAPE,
    TraceError,
    by_requested,
    coverage_errors,
    declaration_errors,
    documents_of_type,
    emit,
    feature_documents,
    load_config,
    read_json,
    remove_inputs,
)

sys.path.insert(
    0, str(Path(__file__).resolve().parents[3] / "scripts" / "doc_structure")
)
from resolve_doc_structure import find_project_root  # noqa: E402

_MENTION = {"dlid": (str,), "line": (int,), "section_id": ID_OR_NONE}
MENTIONS_SHAPE = {
    **SECTIONS_SHAPE,
    "documents": [
        {
            "requested": [(str,)],
            "direct_mentions": [_MENTION],
            "uncounted_mentions": [_MENTION],
            "reference_uses": [_MENTION],
        }
    ],
}

_SEPARATOR = r"[・、]"
#: doc-link と同じ数え方の行（CRLF・LF・CR で区切る）。改行を含めて返す
_LINE = re.compile(r"[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+\Z")


def _load(project_root, feature, documents_file, satisfies_file, sections_file):
    """入力を読んで確かめ、対象の設計書・要件の節の識別子・2 つの結果の文書を返す。"""
    errors = []
    config = load_config(project_root)
    requirements = documents_of_type(config, project_root, REQUIREMENT)
    all_designs = documents_of_type(config, project_root, DESIGN)
    designs = (
        all_designs
        if feature is None
        else feature_documents(config, project_root, all_designs, feature, (), errors)
    )
    if not designs:
        errors.append(
            "宣言された置き場に、設計書がありません"
            if feature is None
            else f"feature {feature!r} の設計書がありません。feature の指定を確かめてください"
        )

    listed = read_json(documents_file, DOCUMENTS_SHAPE, errors)
    satisfies = read_json(satisfies_file, SATISFIES_SHAPE, errors)
    sections = read_json(sections_file, MENTIONS_SHAPE, errors)
    if listed is None or satisfies is None or sections is None:
        raise TraceError(*errors)
    errors.extend(declaration_errors(satisfies))
    errors.extend(
        coverage_errors(
            [*requirements, *all_designs],
            listed,
            (("対応の照会", satisfies), ("節の照会", sections)),
        )
    )
    if errors:
        raise TraceError(*errors)

    declared = by_requested(satisfies)
    requirement_ids = {
        section["section_id"]
        for path in requirements
        for section in declared[path]["sections"]
        if section["section_id"] is not None
    }
    return designs, requirement_ids, declared, by_requested(sections)


def _declarations(document):
    """文書の、識別子のある節の宣言を、節の識別子で引けるようにする。"""
    return {
        section["section_id"]: section["satisfies"]
        for section in document["sections"]
        if section["section_id"] is not None
    }


def build_requests(project_root, feature, files, output):
    """宣言に書く対応を求めて `output` に書く。文書は変えない。"""
    designs, requirement_ids, declared, mentioned = _load(project_root, feature, *files)
    errors = []
    requests = []
    moved = 0
    for path in designs:
        declarations = _declarations(declared[path])
        added = {}
        for mention in mentioned[path]["direct_mentions"]:
            dlid, section = mention["dlid"], mention["section_id"]
            where = f"{path}:{mention['line']} の本文に直接書かれた識別子 {dlid}"
            if dlid not in requirement_ids:
                errors.append(f"{where} は、要件定義書の節を指していません")
            elif section not in declarations:
                errors.append(f"{where} は、識別子のある節の外にあります")
            elif dlid not in declarations[section]:
                added.setdefault(section, {})[dlid] = None
        for section, targets in added.items():
            current = list(dict.fromkeys(declarations[section]))
            requests.append({"section": section, "unconfirmed": [*current, *targets]})
            moved += len(targets)
    if errors:
        raise TraceError(*errors)

    target = Path(output)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(requests, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    except OSError as exc:
        raise TraceError(f"{output} に書けません: {exc}") from exc
    return {"requests_file": str(output), "moved": moved}


def _without_mentions(body, dlids):
    """行（改行を除く）から `dlids` の直書きを消す。`(残り, 消した識別子)` を返し、行ごと消すなら残りは None。"""
    if not dlids:
        return body, set()
    one = "|".join(re.escape(dlid) for dlid in sorted(dlids, key=len, reverse=True))
    listed = rf"\s*(?:{one})(?:\s*{_SEPARATOR}\s*(?:{one}))*\s*"
    groups = re.findall(f"（{listed}）", body)
    rest = re.sub(f"（{listed}）", "", body) if groups else body
    if re.fullmatch(listed, rest):
        return None, set(dlids)
    removed = {d for d in dlids if any(_contains(group, d) for group in groups)}
    if groups and re.fullmatch(rf"(?:\s|{_SEPARATOR})*", rest):
        return None, removed
    return rest, removed


def _contains(group, dlid):
    """識別子と区切りだけの括弧が、`dlid` を要素に持つか。"""
    return dlid in (item.strip() for item in re.split(_SEPARATOR, group[1:-1]))


def _strip_document(text, document):
    """直書きを消した本文と、消した数と、消さずに残した直書き（新しい行番号と識別子）を返す。"""
    by_line = {}
    for mention in document["direct_mentions"]:
        by_line.setdefault(mention["line"], []).append(mention["dlid"])
    ambiguous = {(m["line"], m["dlid"]) for m in document["uncounted_mentions"]}
    linked = {(m["line"], m["dlid"]) for m in document["reference_uses"]}

    kept = []
    removed = 0
    to_rewrite = []
    dropped = False
    lines = _LINE.findall(text)
    for number, line in enumerate(lines, start=1):
        dlids = by_line.get(number, [])
        body = line.rstrip("\r\n")
        ending = line[len(body) :]
        rest, gone = _without_mentions(
            body, {d for d in dlids if (number, d) not in ambiguous}
        )
        for dlid in dlids:
            # 括弧を消しても、同じ行の別の所に残っていれば、文を直す必要がある。同じ行のリンクの
            # ラベルに残るものは、直書きではない
            left = rest is not None and dlid in rest and (number, dlid) not in linked
            if dlid in gone and not left:
                removed += 1
            else:
                to_rewrite.append({"line": len(kept) + 1, "dlid": dlid})
        if rest is None:
            dropped = True
            continue
        if dropped and not rest.strip() and kept and not kept[-1].strip():
            continue  # 行を消したために続いた空行
        dropped = False
        kept.append(rest + ending)

    if dropped and kept:
        # 末尾の行を消した。空行を残さず、元の末尾の改行の有無に合わせる
        while len(kept) > 1 and not kept[-1].strip():
            kept.pop()
        last = kept[-1].rstrip("\r\n")
        tail = lines[-1][len(lines[-1].rstrip("\r\n")) :]
        kept[-1] = last + tail
    return "".join(kept), removed, to_rewrite


def _read_document(project_root, path, mentions, errors):
    """設計書を読み、示された行に直書きがあることを確かめる。無ければ `errors` に足す。"""
    try:
        with open(
            os.path.join(project_root, path), encoding="utf-8", newline=""
        ) as handle:
            text = handle.read()
    except (OSError, UnicodeDecodeError) as exc:
        errors.append(f"{path} を読めません: {exc}")
        return None
    lines = _LINE.findall(text)
    errors.extend(
        f"{path}:{mention['line']} に、識別子 {mention['dlid']} がありません。調べた後に文書が"
        "変わっています。調べる文書の一覧を書き出す所からやり直してください"
        for mention in mentions
        if not 1 <= mention["line"] <= len(lines)
        or mention["dlid"] not in lines[mention["line"] - 1]
    )
    return text


def _replace_document(path, text):
    """一時ファイルに書いてから置き換える。途中で止まっても、壊れた文書を残さない。"""
    target = Path(path).resolve()
    mode = stat.S_IMODE(target.stat().st_mode)
    fd, tmp = tempfile.mkstemp(
        dir=str(target.parent), prefix=f".{target.name}.", suffix=".tmp"
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
            handle.write(text)
        os.chmod(tmp, mode)
        os.replace(tmp, target)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def remove_mentions(project_root, feature, files):
    """宣言に移った直書きを本文から消す。読み取りと検査をすべて終えてから書き始める。"""
    designs, _, declared, mentioned = _load(project_root, feature, *files)
    errors = []
    changes = []
    removed = 0
    to_rewrite = []
    not_moved = []
    for path in designs:
        mentions = mentioned[path]["direct_mentions"]
        if not mentions:
            continue
        text = _read_document(project_root, path, mentions, errors)
        if text is None:
            continue
        declarations = _declarations(declared[path])
        missing = [
            {"path": path, "line": m["line"], "dlid": m["dlid"]}
            for m in mentions
            if m["dlid"] not in declarations.get(m["section_id"], ())
        ]
        if missing:
            not_moved.extend(missing)
            continue
        stripped, count, left = _strip_document(text, mentioned[path])
        removed += count
        to_rewrite.extend({"path": path, **item} for item in left)
        if stripped != text:
            changes.append((path, stripped))
    if errors:
        raise TraceError(*errors)

    written = []
    for path, text in changes:
        try:
            _replace_document(os.path.join(project_root, path), text)
        except OSError as exc:
            raise TraceError(
                f"{path} に書けません: {exc}",
                "ここまでに書き換えた設計書: " + (", ".join(written) or "なし"),
            ) from exc
        written.append(path)
    return {"removed": removed, "to_rewrite": to_rewrite, "not_moved": not_moved}


def _parser():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    requests = sub.add_parser("requests")
    requests.add_argument("--output", required=True)
    for command in (requests, sub.add_parser("remove")):
        target = command.add_mutually_exclusive_group(required=True)
        target.add_argument("--feature")
        target.add_argument("--all", action="store_true")
        command.add_argument("--documents-file", required=True)
        command.add_argument("--satisfies", required=True)
        command.add_argument("--sections", required=True)
        command.add_argument(
            "--project-root",
            default=None,
            help="プロジェクトルートのパス（省略時: 現在のディレクトリ）",
        )
    return parser


def run_cli(argv=None):
    args = _parser().parse_args(argv)
    project_root = (
        os.path.abspath(args.project_root) if args.project_root else find_project_root()
    )
    feature = None if args.all else args.feature
    files = (args.documents_file, args.satisfies, args.sections)
    try:
        if args.command == "requests":
            result = build_requests(project_root, feature, files, args.output)
            remove_inputs(files, "書く対応の一覧は書き終えました")
        else:
            result = remove_mentions(project_root, feature, files)
            remove_inputs(files, "本文の識別子は除き終えました")
    except TraceError as exc:
        emit({"status": "error", "errors": exc.errors})
        return 1
    emit({"status": "ok", **result})
    return 0


if __name__ == "__main__":
    raise SystemExit(run_cli())
