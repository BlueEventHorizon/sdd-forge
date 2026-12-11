#!/usr/bin/env python3
"""計画書のタスクについて、必読文書の土台（RD-01）を集める。

`/forge:start-implement` の必読収集のローカル操作入口。単一 SKILL が所有する決定論的な
実体ロジック（DES-024 §6.1「SKILL ローカル実体」）であり、他 SKILL へ再利用される共有
低レベル script ではない。

集めるのは土台だけである。識別子から現在のパスと位置を得るのは `/forge:resolve-db-ids` であり、
本 script は文書検索を呼ばない。解決が要る識別子を `ids_to_resolve` で返し、オーケストレータが
解決して、それまでの解決結果のファイルをすべて `--resolved-file` に並べて呼び直す（最大 3 回）。
ファイル名の照合で文書を探さない。

1. **1 回目**: タスクの `required_files` を、そのまま加える。`design_section_ids` と
   `required_documents` を、解決すべき識別子として返す
2. **2 回目**: `required_documents` の各文書のパスを加える。`design_section_ids` の各節の位置を
   `design_sections` とし、節を持つ設計書のパスを加える。各設計の節の本文が使うリンクのうち、
   定義の title に識別子を持つものの識別子を、解決すべき識別子として返す
3. **3 回目**: 2 回目の識別子のうち、パスの種別（`.doc_structure.yaml` の宣言）が要件定義書である
   ものを加える。節は、要件の節の位置として `requirement_sections` に載せる。要件定義書でないもの
   （ルール・ADR 等）は加えない。加えた設計書・要件定義書ごとに、組になる全体の文書
   （`spec_type` が `_basic`）を加える。`spec_type` を持たない文書（移行前の文書）は全体を含むので、
   その文書だけで足りる。その文書を `unclassified_documents` で返す
4. 重複を除き、実在しないパスの一覧を返す

補い（既存コードと、タスクに応じた実装ルール）は、この script では行わない。
オーケストレータが検索スキルと Grep で探す。

## 標準出力

0 のとき、結果の JSON（`status: ok`）。識別子を解決できない、組になる全体の文書が無い、
実在しないパスがある、といった事実は、完了を妨げない結果の内容であり、`problems` に載せて 0 で返す。
オーケストレータは、`problems` があれば、任せる前にエラーとして扱い、失敗にする。

- `ids_to_resolve`: まだ解決結果に無い識別子の配列。空でないときは、結果はまだ途中である
- `paths`: 重複を除いたパスの配列（プロジェクトルートからの相対パス）
- `design_sections`・`requirement_sections`: 節の位置 `{"id", "path", "heading", "start_line",
  "end_line"}` の配列。行番号は 1 始まりで、`end_line` の行を含む
- `unclassified_documents`: `spec_type` を持たない設計書・要件定義書のパスの配列
- `missing_paths`: 実在しないパスの配列
- `problems`: 上の事実を自然文にした配列（無ければ空）

`ids_to_resolve` が空で終了コードが 0 のときだけ、`--resolved-file` のファイルを削除する。

1 のとき、エラーの JSON（`status: error`）。`errors` は自然文の配列。

## 終了コード

| code | 意味                                                                                       |
| ---- | ------------------------------------------------------------------------------------------ |
| 0    | 土台を集めた、または解決が要る識別子を返した（問題があることも、結果の内容として 0 で返す） |
| 1    | 区別のないエラー（計画書・タスク・`.doc_structure.yaml`・解決結果を読めない・形が不正 等） |
| 2    | 引数を受理できない（`argparse`）                                                           |
"""

import argparse
import json
import os
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[3] / "scripts"
sys.path.insert(0, str(_SCRIPTS))
sys.path.insert(0, str(_SCRIPTS / "plan"))
sys.path.insert(0, str(_SCRIPTS / "doc_structure"))
from markdown_links import referenced_identifiers  # noqa: E402
from plan_contract import load_plan, validate_task, PlanContractError  # noqa: E402
from resolve_doc_structure import (  # noqa: E402
    find_project_root,
    load_doc_structure,
    match_path,
    validate_doc_structure,
)
from spec_type import SPEC_TYPES, basic_documents, read_spec_type  # noqa: E402

SPECS_CATEGORY = "specs"
DESIGN_DOC_TYPE = "design"
REQUIREMENT_DOC_TYPE = "requirement"
KIND_SECTION = "section"
KIND_DOCUMENT = "document"


def _find_task(plan, task_id, errors):
    tasks = (plan or {}).get("tasks")
    if not isinstance(tasks, list):
        errors.append("計画書に tasks 配列がありません")
        return None
    for index, task in enumerate(tasks):
        if isinstance(task, dict) and task.get("task_id") == task_id:
            errors.extend(validate_task(index, task))
            return task
    errors.append(f"計画書に task_id={task_id!r} のタスクが見つかりません")
    return None


def _load_config(project_root, errors):
    """`.doc_structure.yaml` を読んで検証する。読めないとき `errors` に足して None を返す。"""
    try:
        config, raw_content = load_doc_structure(project_root)
    except FileNotFoundError as exc:
        errors.append(str(exc))
        return None
    validation = validate_doc_structure(config, raw_content)
    if not validation.get("valid"):
        errors.append(f".doc_structure.yaml が不正です: {validation.get('error')}")
        return None
    return config


def load_resolved_items(resolved_files):
    """`/forge:resolve-db-ids` の解決結果（複数のファイル）の `items` を、識別子から引く辞書で返す。

    読めない・形が不正なときは `ValueError` を送出する。
    """
    merged = {}
    for resolved_file in resolved_files:
        merged.update(_load_one(resolved_file))
    return merged


def _load_one(resolved_file):
    try:
        raw = json.loads(Path(resolved_file).read_text(encoding="utf-8"))
    except OSError as exc:
        raise ValueError(
            f"解決結果を読めません: {resolved_file}（{exc.strerror or exc!r}）"
        ) from exc
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(
            f"解決結果が JSON として読めません: {resolved_file}（{exc}）"
        ) from exc
    items = raw.get("items") if isinstance(raw, dict) else None
    if not isinstance(items, list) or not all(
        isinstance(item, dict) and isinstance(item.get("dlid"), str) for item in items
    ):
        raise ValueError(f"解決結果に items 配列がありません: {resolved_file}")
    return {item["dlid"]: item for item in items}


def _section(identifier, item):
    return {
        "id": identifier,
        "path": item["path"],
        "heading": item.get("heading"),
        "start_line": item["start_line"],
        "end_line": item["end_line"],
    }


def _usable(identifier, item, role, problems):
    """解決され、位置を確かめられた項目か。そうでなければ問題に載せて False を返す。"""
    if item.get("status") != "resolved":
        problems.append(f"{role} {identifier} を解決できません（{item.get('status')}）")
        return False
    if not item.get("located"):
        problems.append(
            f"{role} {identifier} の位置を、文書 {item.get('path')} で確かめられません"
        )
        return False
    return True


def _read_lines(project_root, path, problems):
    try:
        return (Path(project_root) / path).read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError) as exc:
        problems.append(f"{path} を読めません（{exc}）")
        return None


def _add(paths, path):
    if path not in paths:
        paths.append(path)


def collect_required_reading(plan, task_id, project_root, resolved_items=None):
    """`(結果 | None, errors)` を返す。`resolved_items` は `load_resolved_items` の戻り値。"""
    errors = []
    task = _find_task(plan, task_id, errors)
    if errors:
        return None, errors
    config = _load_config(project_root, errors)
    if config is None:
        return None, errors
    resolved = resolved_items or {}

    paths = []
    problems = []
    design_sections = []
    requirement_sections = []
    for path in task["required_files"]:
        _add(paths, path)

    first = list(dict.fromkeys(task["design_section_ids"] + task["required_documents"]))
    pending = [i for i in first if i not in resolved]
    if pending:
        return _result(pending, paths, [], [], [], project_root, problems), []

    for identifier in task["required_documents"]:
        item = resolved[identifier]
        if not _usable(identifier, item, "必読の文書", problems):
            continue
        if item.get("kind") != KIND_DOCUMENT:
            problems.append(f"必読の文書 {identifier} は文書ではなく節を指しています")
            continue
        _add(paths, item["path"])

    linked = []
    specs = []  # (パス, 種類) の組。組になる全体の文書を求める対象
    for identifier in task["design_section_ids"]:
        item = resolved[identifier]
        if not _usable(identifier, item, "設計の節", problems):
            continue
        if item.get("kind") != KIND_SECTION:
            problems.append(f"設計の節 {identifier} は節ではなく文書を指しています")
            continue
        if (
            match_path(config, SPECS_CATEGORY, item["path"], project_root)[1]
            != DESIGN_DOC_TYPE
        ):
            problems.append(
                f"設計の節 {identifier} は設計書の節ではありません: {item['path']}"
            )
            continue
        design_sections.append(_section(identifier, item))
        _add(paths, item["path"])
        specs.append((item["path"], DESIGN_DOC_TYPE))
        lines = _read_lines(project_root, item["path"], problems)
        if lines is not None:
            for found in referenced_identifiers(
                lines, item["start_line"] - 1, item["end_line"]
            ):
                if found not in linked and found not in first:
                    linked.append(found)

    pending = [i for i in linked if i not in resolved]
    if pending:
        return (
            _result(pending, paths, design_sections, [], [], project_root, problems),
            [],
        )

    for identifier in linked:
        item = resolved[identifier]
        if not _usable(identifier, item, "設計の節が参照する文書", problems):
            continue
        doc_type = match_path(config, SPECS_CATEGORY, item["path"], project_root)[1]
        if doc_type != REQUIREMENT_DOC_TYPE:
            continue
        if item.get("kind") == KIND_SECTION:
            requirement_sections.append(_section(identifier, item))
        _add(paths, item["path"])
        specs.append((item["path"], REQUIREMENT_DOC_TYPE))

    unclassified = []
    for path, doc_type in list(dict.fromkeys(specs)):
        value, problem = read_spec_type(Path(project_root) / path)
        if problem:
            problems.append(problem)
        elif value is None:
            if path not in unclassified:
                unclassified.append(path)
        elif value not in SPEC_TYPES[doc_type]:
            problems.append(
                f"{path} の spec_type {value!r} は、{doc_type} の文書の値ではありません"
            )
        elif value == SPEC_TYPES[doc_type][1]:
            found, found_problems = basic_documents(
                config, project_root, path, doc_type
            )
            problems.extend(found_problems)
            for basic in found:
                _add(paths, basic)

    return (
        _result(
            [],
            paths,
            design_sections,
            requirement_sections,
            unclassified,
            project_root,
            problems,
        ),
        [],
    )


def _result(
    pending,
    paths,
    design_sections,
    requirement_sections,
    unclassified,
    project_root,
    problems,
):
    missing = [p for p in paths if not os.path.exists(os.path.join(project_root, p))]
    if missing:
        problems = problems + [f"実在しないパスがあります: {missing}"]
    return {
        "ids_to_resolve": pending,
        "paths": paths,
        "design_sections": design_sections,
        "requirement_sections": requirement_sections,
        "unclassified_documents": unclassified,
        "missing_paths": missing,
        "problems": problems,
    }


def _emit(payload):
    json.dump(payload, sys.stdout, ensure_ascii=False, sort_keys=True)
    sys.stdout.write("\n")


def run_cli(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan-path", required=True)
    parser.add_argument("--task-id", required=True)
    parser.add_argument(
        "--project-root",
        default=None,
        help="プロジェクトルートのパス（省略時: .git/.claude を遡って自動検出）",
    )
    parser.add_argument(
        "--resolved-file",
        action="append",
        default=[],
        help="resolve-db-ids スキルが返した解決結果のファイルのパス（それまでのすべてを並べる）",
    )
    args = parser.parse_args(argv)

    try:
        project_root = (
            os.path.abspath(args.project_root)
            if args.project_root
            else find_project_root()
        )
        plan = load_plan(args.plan_path)
        resolved_items = load_resolved_items(args.resolved_file)
    except (PlanContractError, RuntimeError, ValueError) as exc:
        _emit({"status": "error", "errors": [str(exc)]})
        return 1

    result, errors = collect_required_reading(
        plan, args.task_id, project_root, resolved_items
    )
    if errors:
        _emit({"status": "error", "errors": errors})
        return 1

    if not result["ids_to_resolve"]:
        for resolved_file in args.resolved_file:
            Path(resolved_file).unlink(missing_ok=True)
    _emit({"status": "ok", **result})
    return 0


if __name__ == "__main__":
    raise SystemExit(run_cli())
