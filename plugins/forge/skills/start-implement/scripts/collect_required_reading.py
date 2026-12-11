#!/usr/bin/env python3
"""計画書のタスクについて、必読文書の土台（RD-01）を集める。

`/forge:start-implement` の必読収集のローカル操作入口。単一 SKILL が所有する決定論的な
実体ロジック（DES-024 §6.1「SKILL ローカル実体」）であり、他 SKILL へ再利用される共有
低レベル script ではない。

集めるのは土台だけである。

1. 計画書のタスクの `required_reading` を、そのまま加える
2. タスクの `design_id` が `null` でなければ、設計書のパスを求めて加える
   （設計書の解決は `resolve_doc_structure.py` の `find_doc`、`--find-in design` と同じ）
3. その設計に対応する要件を、計画書の `design_traceability`（`design_id` が一致する要素の
   `requirement_ids`）から求める。要件の値は、要件の文書検索のための識別子（要件の単位が節なら
   節の、文書なら文書の識別子）である。識別子から現在のパスと位置を得るのは
   `/forge:resolve-db-ids` であり、本 script は文書検索を呼ばない。そのため 2 回に分けて呼ぶ
   - 1 回目（`--resolved-file` なし）: 解決すべき識別子を `unresolved_requirement_ids` で返す
   - 2 回目（`--resolved-file` に `/forge:resolve-db-ids` が返したパスを渡す）: 解決結果から、
     要件定義書のパスを土台に加え、要件の節の位置を `requirement_sections` で返す。解決結果は
     `/forge:resolve-db-ids` が検査済みであり、本 script はもう一度は検査しない。読み終えたら
     解決結果のファイルを削除する（終了コード 0 のときだけ）
4. 重複を除き、実在しないパスの一覧を返す

補い（既存コードと、タスクに応じた実装ルール）は、この script では行わない。
オーケストレータが検索スキルと Grep で探す。

## 標準出力

0 のとき、結果の JSON（`status: ok`）。設計書が見つからない・複数見つかる、要件を解決
できない、実在しないパスがある、といった事実は、完了を妨げない結果の内容であり、
`design_lookup` / `missing_paths` / `problems` に載せて 0 で返す。
オーケストレータは、`problems` があれば、任せる前にエラーとして扱い、失敗にする。

- `paths`: 重複を除いたパスの配列（プロジェクトルートからの相対パス）
- `design_lookup`: `{"status": "not_applicable" | "found" | "not_found" | "ambiguous", "design_id": ..., "matches": [...]}`
- `requirement_ids`: 設計に対応する要件の識別子の配列（計画書の順。設計が無いときは空）
- `unresolved_requirement_ids`: 解決結果に無い要件の識別子の配列（1 回目はすべて）
- `requirement_sections`: 位置が分かった要件ごとの `{"requirement_id", "label", "kind", "path",
  "heading", "start_line", "end_line"}` の配列（計画書の順）。行番号は 1 始まりで、`end_line` の
  行を含む。`kind` が `document` のときは `heading` が `null` で、文書の全体を指す
- `missing_paths`: 実在しないパスの配列
- `problems`: 上の事実を自然文にした配列（無ければ空）。2 回目に、解決結果に無い要件・解決
  されていない要件・位置を確かめられなかった要件があることも、ここに載る

1 のとき、エラーの JSON（`status: error`）。`errors` は自然文の配列。

## 終了コード

| code | 意味                                                                                         |
| ---- | -------------------------------------------------------------------------------------------- |
| 0    | 土台を集めた（設計書が見つからない・実在しないパスがあることも、結果の内容として 0 で返す）  |
| 1    | 区別のないエラー（計画書・タスク・`.doc_structure.yaml`・解決結果を読めない・形が不正 等）   |
| 2    | 引数を受理できない（`argparse`）                                                             |
"""

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts" / "plan"))
from plan_contract import load_plan, PlanContractError  # noqa: E402

sys.path.insert(
    0, str(Path(__file__).resolve().parents[3] / "scripts" / "doc_structure")
)
from resolve_doc_structure import (  # noqa: E402
    find_doc,
    find_project_root,
    load_doc_structure,
    validate_doc_structure,
)

DESIGN_DOC_TYPE = "design"
DESIGN_CATEGORY = "specs"


def _find_task(plan, task_id, errors):
    tasks = (plan or {}).get("tasks")
    if not isinstance(tasks, list):
        errors.append("計画書に tasks 配列がありません")
        return None
    for task in tasks:
        if isinstance(task, dict) and task.get("task_id") == task_id:
            return task
    errors.append(f"計画書に task_id={task_id!r} のタスクが見つかりません")
    return None


def _task_required_reading(task, errors):
    reading = task.get("required_reading")
    if not isinstance(reading, list) or not all(
        isinstance(p, str) and p.strip() for p in reading
    ):
        errors.append(
            f"タスク {task.get('task_id')!r} の required_reading が空でない文字列の配列ではありません"
        )
        return []
    return [p.strip() for p in reading]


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


def _requirement_ids(plan, design_id):
    """設計に対応する要件の識別子を、計画書の設計の対応関係（design_traceability）から求める。"""
    for entry in (plan or {}).get("design_traceability") or []:
        if isinstance(entry, dict) and entry.get("design_id") == design_id:
            ids = entry.get("requirement_ids")
            if isinstance(ids, list):
                return list(
                    dict.fromkeys(i for i in ids if isinstance(i, str) and i.strip())
                )
    return []


def _requirement_labels(plan):
    """要件の識別子から、人が読む名前（requirements_traceability の label）を引く辞書を返す。"""
    labels = {}
    for entry in (plan or {}).get("requirements_traceability") or []:
        if isinstance(entry, dict) and isinstance(entry.get("requirement_id"), str):
            labels[entry["requirement_id"]] = entry.get("label")
    return labels


def _lookup_design(design_id, project_root, errors):
    """設計書のパスを求める。`(design_lookup, 設計書のパス | None)` を返す。"""
    if design_id is None:
        return {"status": "not_applicable", "design_id": None, "matches": []}, None
    if not isinstance(design_id, str) or not design_id.strip():
        errors.append("タスクの design_id が null でも空でない文字列でもありません")
        return None, None
    design_id = design_id.strip()

    config = _load_config(project_root, errors)
    if config is None:
        return None, None
    found = find_doc(config, DESIGN_CATEGORY, DESIGN_DOC_TYPE, design_id, project_root)
    if found.get("status") != "ok":
        errors.append(str(found.get("message")))
        return None, None
    matches = list(found["matches"])
    status = {0: "not_found", 1: "found"}.get(len(matches), "ambiguous")
    lookup = {"status": status, "design_id": design_id, "matches": matches}
    return lookup, (matches[0] if status == "found" else None)


def _design_problem(lookup):
    if lookup["status"] == "not_found":
        return f"設計の識別子 {lookup['design_id']} の設計書が見つかりません"
    if lookup["status"] == "ambiguous":
        return (
            f"設計の識別子 {lookup['design_id']} の設計書が複数見つかりました: "
            f"{lookup['matches']}"
        )
    return None


def load_resolved_items(resolved_file):
    """`/forge:resolve-db-ids` の解決結果の `items` を、識別子から引く辞書で返す。

    読めない・形が不正なときは `ValueError` を送出する。
    """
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


def _requirement_sections(requirement_ids, resolved_items, labels):
    """`(requirement_sections, unresolved_ids, problems)` を返す。"""
    if resolved_items is None:
        return [], list(requirement_ids), []
    sections = []
    unresolved = []
    problems = []
    for requirement_id in requirement_ids:
        item = resolved_items.get(requirement_id)
        name = labels.get(requirement_id) or requirement_id
        if item is None:
            unresolved.append(requirement_id)
            continue
        if item.get("status") != "resolved":
            problems.append(
                f"要件 {name}（{requirement_id}）を解決できません（{item.get('status')}）"
            )
            continue
        if not item.get("located"):
            problems.append(
                f"要件 {name}（{requirement_id}）の位置を、文書 {item.get('path')} で確かめられません"
            )
            continue
        sections.append(
            {
                "requirement_id": requirement_id,
                "label": labels.get(requirement_id),
                "kind": item["kind"],
                "path": item["path"],
                "heading": item.get("heading"),
                "start_line": item["start_line"],
                "end_line": item["end_line"],
            }
        )
    if unresolved:
        problems.append(f"解決結果に無い要件があります: {unresolved}")
    return sections, unresolved, problems


def collect_required_reading(plan, task_id, project_root, resolved_items=None):
    """`(結果 | None, errors)` を返す。`resolved_items` は `load_resolved_items` の戻り値。"""
    errors = []
    task = _find_task(plan, task_id, errors)
    if task is None:
        return None, errors
    base = _task_required_reading(task, errors)
    design_id = task.get("design_id")
    lookup, design_path = _lookup_design(design_id, project_root, errors)
    if errors:
        return None, errors

    requirement_ids = (
        _requirement_ids(plan, lookup["design_id"]) if lookup["design_id"] else []
    )
    sections, unresolved, requirement_problems = _requirement_sections(
        requirement_ids, resolved_items, _requirement_labels(plan)
    )

    paths = []
    for path in (
        base
        + ([design_path] if design_path else [])
        + [section["path"] for section in sections]
    ):
        if path not in paths:
            paths.append(path)

    missing = [p for p in paths if not os.path.exists(os.path.join(project_root, p))]

    problems = []
    design_problem = _design_problem(lookup)
    if design_problem:
        problems.append(design_problem)
    problems.extend(requirement_problems)
    if missing:
        problems.append(f"実在しないパスがあります: {missing}")

    return {
        "paths": paths,
        "design_lookup": lookup,
        "requirement_ids": requirement_ids,
        "unresolved_requirement_ids": unresolved,
        "requirement_sections": sections,
        "missing_paths": missing,
        "problems": problems,
    }, []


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
        default=None,
        help="resolve-db-ids スキルが返した解決結果のファイルのパス（2 回目に渡す）",
    )
    args = parser.parse_args(argv)

    try:
        project_root = (
            os.path.abspath(args.project_root)
            if args.project_root
            else find_project_root()
        )
        plan = load_plan(args.plan_path)
        resolved_items = (
            load_resolved_items(args.resolved_file) if args.resolved_file else None
        )
    except (PlanContractError, RuntimeError, ValueError) as exc:
        _emit({"status": "error", "errors": [str(exc)]})
        return 1

    result, errors = collect_required_reading(
        plan, args.task_id, project_root, resolved_items
    )
    if errors:
        _emit({"status": "error", "errors": errors})
        return 1

    if args.resolved_file:
        Path(args.resolved_file).unlink(missing_ok=True)
    _emit({"status": "ok", **result})
    return 0


if __name__ == "__main__":
    raise SystemExit(run_cli())
