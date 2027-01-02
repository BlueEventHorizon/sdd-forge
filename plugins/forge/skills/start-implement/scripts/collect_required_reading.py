#!/usr/bin/env python3
"""計画書のタスクについて、必読文書の土台（RD-01）を集める。

`/forge:start-implement` の必読収集のローカル操作入口。単一 SKILL が所有する決定論的な
実体ロジック（DES-024 §6.1「SKILL ローカル実体」）であり、他 SKILL へ再利用される共有
低レベル script ではない。

集めるのは土台だけである。タスクが満たす要件（設計の節の充足の宣言が決める）と、設計の節が参照する
文書（本文のリンクが決める）を分けて返す（DES-102「必読の収集と受け渡し」）。

識別子の位置・充足の宣言・本文のリンクは doc-link が読む。本 script は、文書の本文を読まず、doc-link が
返した結果ファイルから求める。識別子の書式は解釈せず、文字列として比べるだけである。doc-link を呼ぶのは
オーケストレータなので、次に調べるものを返し、結果を添えて呼び直してもらう（最大 3 回）。

| 回 | 受け取るもの                                                | 返すもの                                           |
| -- | ----------------------------------------------------------- | -------------------------------------------------- |
| 1  | タスク                                                      | `ids_to_resolve`（タスクの設計の節と必読の文書）と、`documents_file`（宣言された置き場の、すべての設計書のパスの JSON 配列を書いたファイル） |
| 2  | 1 の識別子の位置、`documents_file` の対応の照会と節の照会   | `ids_to_resolve`（設計の節が満たすと宣言した要件の節と、本文のリンクが指す識別子）。1 つも無ければ結果 |
| 3  | 2 に、2 の識別子の位置を加えたもの                          | 結果                                               |

宣言とリンクは、設計の節の行の範囲の中にあるものを集める。設計の節が子を持つときに、子の分も
集めるためである。

## 引数

- `--documents-file`（必須）: 1 回目に本 script が書き、2 回目から読むファイル
- `--resolved-file`（繰り返せる）: `/doc-link:read-sections --paths-only` の結果ファイル。それまでのすべてを
  並べる。1 つも無ければ 1 回目である
- `--satisfies`・`--sections`: `documents_file` を渡した `/doc-link:check-satisfies` と
  `/doc-link:list-sections` の結果ファイル。2 回目から渡す

補い（既存コードと、タスクに応じた実装ルール）は、この script では行わない。
オーケストレータが検索スキルと Grep で探す。

## 標準出力

0 のとき、結果の JSON（`status: ok`）。

- `ids_to_resolve`: まだ位置を調べていない識別子の配列。空でないときは、結果はまだ途中である
- `documents_file`: 1 回目だけが持つ
- `paths`: 全文を読む文書の、重複を除いたパスの配列（プロジェクトルートからの相対パス）。タスクの
  `required_files`・必読の文書・設計書・満たす要件の要件定義書と、設計書・要件定義書ごとの、同じ feature の
  組になる基本の文書（`spec_type` が `_basic`）である。組になる基本の文書が無くても、問題にしない。feature の
  外にある基本の文書（プロジェクト全体の基本設計など）は、タスクの `required_documents` が指す
- `design_sections`・`requirement_sections`: タスクの設計の節と、それが満たすと宣言した要件の節の位置
  `{"id", "path", "heading", "start_line", "end_line"}` の配列。行番号は 1 始まりで、`end_line` の行を含む
- `referenced_sections`: 本文のリンクが指す節か文書のうち、`requirement_sections`・タスクの設計の節・必読の
  文書のどれでもないものの位置（同じ形）。種別を問わない。文書の全体を指すものは `heading` が null である。
  全文を読む文書ではないので、`paths` に入れない
- `missing_paths`: `paths` のうち、実在しないもの
- `problems`: 次の事実を自然文にした配列（無ければ空）。完了を妨げない結果の内容であり、0 で返す。
  オーケストレータは、`problems` があれば、任せる前にエラーとして扱う
  - 位置の定まらない識別子、節と文書の取り違え
  - 設計の節が設計書の節でない、宣言が要件定義書の節でないものを指している
  - タスクの設計書（設計の節を持つ文書の全体）に、本文に直接書かれた識別子か、充足の宣言の誤りがある
  - 実在しないパス、`spec_type` の誤り

`ids_to_resolve` が空で終了コードが 0 のときだけ、渡されたファイルをすべて削除する。

1 のとき、エラーの JSON（`status: error`）。`errors` は自然文の配列。渡されたファイルは残す。

## 終了コード

| code | 意味                                                                                      |
| ---- | ----------------------------------------------------------------------------------------- |
| 0    | 土台を集めた、または次に調べるものを返した（問題があることも、結果の内容として 0 で返す） |
| 1    | 区別のないエラー                                                                          |
| 2    | 引数を受理できない（`argparse`）                                                          |

1 になるのは、計画書・タスク・`.doc_structure.yaml` が不正、渡されたファイルを読めない・形が違う、
設計書が 2 つの結果に揃っていないときなどである。
"""

import argparse
import os
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[3] / "scripts"
sys.path.insert(0, str(_SCRIPTS))
sys.path.insert(0, str(_SCRIPTS / "plan"))
sys.path.insert(0, str(_SCRIPTS / "doc_structure"))
from plan_contract import load_plan, validate_task, PlanContractError  # noqa: E402
from resolve_doc_structure import find_project_root  # noqa: E402
from spec_type import basic_documents  # noqa: E402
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
    load_config,
    read_json,
    remove_inputs,
    write_documents,
)

KIND_SECTION = "section"
KIND_DOCUMENT = "document"

RESOLVED_SHAPE = {
    "items": [
        {
            "dlid": (str,),
            "kind": (str,),
            "path": (str,),
            "heading": ID_OR_NONE,
            "start_line": (int,),
            "end_line": (int,),
        }
    ],
    "unresolved": [{"dlid": (str,), "message": (str,)}],
}
_USE = {"dlid": (str,), "line": (int,)}
USES_SHAPE = {
    **SECTIONS_SHAPE,
    "documents": [
        {"requested": [(str,)], "direct_mentions": [_USE], "reference_uses": [_USE]}
    ],
}


class Locations:
    """read-sections の結果（複数のファイル）をまとめた、識別子の位置と、定まらない理由。"""

    def __init__(self, results):
        self.items = {i["dlid"]: i for r in results for i in r["items"]}
        self.unresolved = {
            u["dlid"]: u["message"] for r in results for u in r["unresolved"]
        }

    def pending(self, identifiers):
        return [
            i for i in identifiers if i not in self.items and i not in self.unresolved
        ]

    def find(self, identifier, role, problems, kind=None):
        """識別子の位置を返す。定まらない・`kind` でないときは、問題に載せて None を返す。"""
        item = self.items.get(identifier)
        if item is None:
            problems.append(
                f"{role} {identifier} の位置が定まりません: {self.unresolved[identifier]}"
            )
            return None
        if kind is not None and item["kind"] != kind:
            expected, actual = (
                ("節", "文書") if kind == KIND_SECTION else ("文書", "節")
            )
            problems.append(
                f"{role} {identifier} は{expected}ではなく{actual}を指しています: {item['path']}"
            )
            return None
        return item


def _find_task(plan, task_id):
    tasks = plan.get("tasks") if isinstance(plan, dict) else None
    if not isinstance(tasks, list):
        raise TraceError("計画書に tasks 配列がありません")
    for index, task in enumerate(tasks):
        if isinstance(task, dict) and task.get("task_id") == task_id:
            errors = validate_task(index, task)
            if errors:
                raise TraceError(*errors)
            return task
    raise TraceError(f"計画書に task_id={task_id!r} のタスクが見つかりません")


def _section(item):
    return {
        "id": item["dlid"],
        "path": item["path"],
        "heading": item["heading"],
        "start_line": item["start_line"],
        "end_line": item["end_line"],
    }


def _add(values, value):
    if value not in values:
        values.append(value)


def _load_results(designs, documents_file, resolved_files, satisfies_file, uses_file):
    """渡されたファイルを読んで確かめ、`(識別子の位置, 対応の結果, 節の結果)` を返す。"""
    errors = []
    listed = read_json(documents_file, DOCUMENTS_SHAPE, errors)
    resolved = [read_json(path, RESOLVED_SHAPE, errors) for path in resolved_files]
    satisfies = read_json(satisfies_file, SATISFIES_SHAPE, errors)
    uses = read_json(uses_file, USES_SHAPE, errors)
    if errors:
        raise TraceError(*errors)
    errors = coverage_errors(
        designs, listed, (("対応の照会", satisfies), ("節の照会", uses))
    )
    if errors:
        raise TraceError(*errors)
    return Locations(resolved), satisfies, uses


def _document_problems(path, satisfies, uses):
    """タスクの設計書の全体にある、直書きと、充足の宣言の誤りを返す。"""
    found = []
    mentions = by_requested(uses)[path]["direct_mentions"]
    if mentions:
        places = ", ".join(f"{m['line']} 行目の {m['dlid']}" for m in mentions)
        found.append(
            f"設計書 {path} の本文に、識別子が直接書かれています（{places}）。"
            "先に、充足の宣言への移行（migrate-satisfies スキル）が要ります"
        )
    own = by_requested(satisfies)[path]["path"]
    found.extend(
        declaration_errors(
            {"errors": [e for e in satisfies["errors"] if e["path"] == own]}
        )
    )
    return found


def _links_of(item, satisfies, uses):
    """設計の節の行の範囲にある、`(宣言した識別子, 本文のリンクが指す識別子)` を返す。"""

    def inside(line):
        return item["start_line"] <= line <= item["end_line"]

    declared = [
        target
        for section in by_requested(satisfies)[item["path"]]["sections"]
        if inside(section["start_line"])
        for target in section["satisfies"]
    ]
    referenced = [
        use["dlid"]
        for use in by_requested(uses)[item["path"]]["reference_uses"]
        if inside(use["line"])
    ]
    return declared, referenced


def collect_required_reading(
    plan,
    task_id,
    project_root,
    documents_file,
    resolved_files=(),
    satisfies_file=None,
    sections_file=None,
):
    """次に調べるもの、または結果を返す。返せないときは `TraceError` を送出する。"""
    task = _find_task(plan, task_id)
    config = load_config(project_root)
    first = list(dict.fromkeys(task["design_section_ids"] + task["required_documents"]))
    result = {
        "ids_to_resolve": [],
        "paths": [],
        "design_sections": [],
        "requirement_sections": [],
        "referenced_sections": [],
        "missing_paths": [],
        "problems": [],
    }
    paths, problems = result["paths"], result["problems"]
    for path in task["required_files"]:
        _add(paths, path)

    if not resolved_files:
        result.update(write_documents(project_root, documents_file, (DESIGN,)))
        return _finish(result, project_root, first)

    designs = documents_of_type(config, project_root, DESIGN)
    locations, satisfies, uses = _load_results(
        designs, documents_file, resolved_files, satisfies_file, sections_file
    )
    pending = locations.pending(first)
    if pending:
        return _finish(result, project_root, pending)

    for identifier in task["required_documents"]:
        item = locations.find(identifier, "必読の文書", problems, KIND_DOCUMENT)
        if item is not None:
            _add(paths, item["path"])

    declared = []
    referenced = []
    specs = []  # (パス, 種類) の組。組になる基本の文書を求める対象
    for identifier in task["design_section_ids"]:
        item = locations.find(identifier, "設計の節", problems, KIND_SECTION)
        if item is None:
            continue
        if item["path"] not in designs:
            problems.append(
                f"設計の節 {identifier} は設計書の節ではありません: {item['path']}"
            )
            continue
        result["design_sections"].append(_section(item))
        _add(paths, item["path"])
        _add(specs, (item["path"], DESIGN))
        found_declared, found_referenced = _links_of(item, satisfies, uses)
        for target in found_declared:
            _add(declared, target)
        for target in found_referenced:
            _add(referenced, target)
    for path, _ in specs:
        problems.extend(_document_problems(path, satisfies, uses))
    referenced = [i for i in referenced if i not in declared and i not in first]

    pending = locations.pending(declared + referenced)
    if pending:
        return _finish(result, project_root, pending)

    requirements = documents_of_type(config, project_root, REQUIREMENT)
    for identifier in declared:
        item = locations.find(identifier, "満たす要件の節", problems, KIND_SECTION)
        if item is None:
            continue
        if item["path"] not in requirements:
            problems.append(
                f"充足の宣言が指す {identifier} は、要件定義書の節ではありません: {item['path']}"
            )
            continue
        result["requirement_sections"].append(_section(item))
        _add(paths, item["path"])
        _add(specs, (item["path"], REQUIREMENT))
    for identifier in referenced:
        item = locations.find(identifier, "設計の節が参照する識別子", problems)
        if item is not None:
            result["referenced_sections"].append(_section(item))

    for path, doc_type in specs:
        found, found_problems = basic_documents(config, project_root, path, doc_type)
        for problem in found_problems:
            _add(problems, problem)
        for basic in found:
            _add(paths, basic)
    return _finish(result, project_root, [])


def _finish(result, project_root, pending):
    missing = [
        p for p in result["paths"] if not os.path.exists(os.path.join(project_root, p))
    ]
    if missing:
        result["problems"].append(f"実在しないパスがあります: {missing}")
    return {**result, "ids_to_resolve": pending, "missing_paths": missing}


def _parser():
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan-path", required=True)
    parser.add_argument("--task-id", required=True)
    parser.add_argument(
        "--project-root",
        default=None,
        help="プロジェクトルートのパス（省略時: .git/.claude を遡って自動検出）",
    )
    parser.add_argument(
        "--documents-file",
        required=True,
        help="調べる設計書の一覧のファイル（1 回目に書き、2 回目から読む）",
    )
    parser.add_argument(
        "--resolved-file",
        action="append",
        default=[],
        help="read-sections の結果ファイル（それまでのすべてを並べる）",
    )
    parser.add_argument("--satisfies", help="check-satisfies の結果ファイル")
    parser.add_argument("--sections", help="list-sections の結果ファイル")
    return parser


def run_cli(argv=None):
    parser = _parser()
    args = parser.parse_args(argv)
    later = (bool(args.resolved_file), bool(args.satisfies), bool(args.sections))
    if any(later) and not all(later):
        parser.error(
            "--resolved-file・--satisfies・--sections は、2 回目からすべて渡す"
        )

    try:
        project_root = (
            os.path.abspath(args.project_root)
            if args.project_root
            else find_project_root()
        )
        result = collect_required_reading(
            load_plan(args.plan_path),
            args.task_id,
            project_root,
            args.documents_file,
            args.resolved_file,
            args.satisfies,
            args.sections,
        )
        if not result["ids_to_resolve"]:
            inputs = (
                args.documents_file,
                args.satisfies,
                args.sections,
                *args.resolved_file,
            )
            remove_inputs(dict.fromkeys(inputs), "必読文書は集め終えました")
    except TraceError as exc:
        emit({"status": "error", "errors": exc.errors})
        return 1
    except (PlanContractError, RuntimeError, ValueError) as exc:
        emit({"status": "error", "errors": [str(exc)]})
        return 1
    emit({"status": "ok", **result})
    return 0


if __name__ == "__main__":
    raise SystemExit(run_cli())
