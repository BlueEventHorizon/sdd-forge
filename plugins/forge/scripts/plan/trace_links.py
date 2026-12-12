#!/usr/bin/env python3
"""feature の要件・設計・計画の対応を、節の文書検索の識別子でたどり、漏れを返す CLI。

`/forge:start-design`（要件漏れ）と `/forge:start-plan`（要件漏れ・設計漏れ・計画漏れ）が使う。
複数のスキルが同じ処理を使うため、プラグイン直下の `scripts/plan/` に置く。

参照元の箇所は自分で探さない。参照元を探すのは `/forge:find-db-referrers` であり、本 CLI は
探す識別子を返し（`targets`）、その明細を受け取って対応と漏れを求める（`report`）。

数える節:

- **要件の節**: feature の要件定義書のうち、`spec_type` が `requirement_detail` の文書の、子の見出しを
  持たない節
- **詳細設計の節**: feature の設計書のうち、`spec_type` が `design_detail` の文書の、子の見出しを
  持たない節

漏れ:

- **要件漏れ**: feature の設計書のどの節からも参照されていない要件の節
- **設計漏れ**: どのタスクの `design_section_ids` にも無い詳細設計の節（`--plan-path` のときだけ）
- **計画漏れ**: 参照している設計の節が、どのタスクの `design_section_ids` にも無い要件の節。要件漏れの
  節は含めない（`--plan-path` のときだけ）

`spec_type` を持たない文書（移行前の文書）は、数える母集団に入れず、`unclassified_documents` で
返す。黙って漏れに数えたり、黙って外したりしないためである。ただし、その設計書からの参照は、
要件の節を参照する設計の節として数える。

## サブコマンド

- `targets --feature <feature>`: 探す識別子（要件の節の識別子）を `requirement_section_ids` で返す
- `report --feature <feature> --referrers-file <明細> [--plan-path <計画書>]`: 対応と漏れを返す。
  明細は `/forge:find-db-referrers` が返したファイルで、`targets` の識別子と同じ集合を持つこと

## 標準出力

0 のとき `status: ok` の JSON。節は `{"id", "path", "heading"}` で表す。

- `targets`: `requirement_section_ids`・`unclassified_documents`・`problems`
- `report`: `requirement_omissions`・`design_omissions`・`plan_omissions`（計画書が無いときは
  後ろの 2 つは null）・`links`（要件の節ごとの、参照している設計の節の識別子）・
  `unclassified_documents`・`problems`

`problems` は、漏れの判定を確かにできない事実（見出しに識別子が無い・節の識別子の無い参照の箇所・
読めない文書など）の自然文である。

1 のとき `status: error` の JSON。`errors` は自然文の配列。

## 終了コード

| code | 意味                                                                                         |
| ---- | -------------------------------------------------------------------------------------------- |
| 0    | 結果を返した（漏れや問題があっても 0）                                                       |
| 1    | 区別のないエラー（`.doc_structure.yaml`・計画書・明細を読めない、明細の識別子が合わない 等） |
| 2    | 引数を受理できない（`argparse`）                                                             |
"""

import argparse
import json
import os
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_SCRIPTS))
sys.path.insert(0, str(_SCRIPTS / "plan"))
sys.path.insert(0, str(_SCRIPTS / "doc_structure"))
import markdown_sections  # noqa: E402
from plan_contract import PlanContractError, load_plan  # noqa: E402
from resolve_doc_structure import (  # noqa: E402
    feature_of_path,
    find_project_root,
    load_doc_structure,
    resolve_files_by_doc_type,
    validate_doc_structure,
)
from spec_type import SPEC_TYPES, read_spec_type  # noqa: E402

SPECS_CATEGORY = "specs"
REQUIREMENT = "requirement"
DESIGN = "design"


class TraceError(Exception):
    """結果を返せないエラー。"""


def _load_config(project_root):
    try:
        config, raw_content = load_doc_structure(project_root)
    except FileNotFoundError as exc:
        raise TraceError(str(exc)) from exc
    validation = validate_doc_structure(config, raw_content)
    if not validation.get("valid"):
        raise TraceError(f".doc_structure.yaml が不正です: {validation.get('error')}")
    return config


def _feature_documents(config, project_root, doc_type, feature):
    """feature の、種類が `doc_type` の文書のパスを、パスの順で返す。"""
    found = []
    for path in sorted(
        resolve_files_by_doc_type(config, SPECS_CATEGORY, doc_type, project_root)
    ):
        owner = feature_of_path(config, SPECS_CATEGORY, path, project_root)
        if owner.get("status") == "ok" and owner.get("feature") == feature:
            found.append(path)
    return found


def _read_lines(project_root, path, problems):
    try:
        return (Path(project_root) / path).read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError) as exc:
        problems.append(f"{path} を読めません（{exc}）")
        return None


def _classify(project_root, paths, doc_type, problems, unclassified):
    """個別の文書（`_detail`）のパスを返す。`spec_type` の無い文書を `unclassified` に足す。"""
    detail = []
    for path in paths:
        value, problem = read_spec_type(Path(project_root) / path)
        if problem:
            problems.append(problem)
        elif value is None:
            unclassified.append(path)
        elif value not in SPEC_TYPES[doc_type]:
            problems.append(
                f"{path} の spec_type {value!r} は、{doc_type} の文書の値ではありません"
            )
        elif value == SPEC_TYPES[doc_type][1]:
            detail.append(path)
    return detail


def _leaf_sections(project_root, paths, problems):
    """文書の、子の見出しを持たない節を `{"id", "path", "heading"}` で返す。"""
    found = []
    for path in paths:
        lines = _read_lines(project_root, path, problems)
        if lines is None:
            continue
        for section in markdown_sections.leaves(markdown_sections.sections(lines)):
            identifier = section.identifier
            if identifier is None:
                problems.append(
                    f"{path}:{section.start_line} の見出しに文書検索の識別子がありません: {section.text}"
                )
                continue
            found.append(
                {
                    "id": identifier,
                    "path": path,
                    "heading": markdown_sections.strip_identifier(section.text),
                }
            )
    return found


def _population(project_root, feature):
    """`(要件の節, 詳細設計の節, feature の設計書, 分類できない文書, 問題)` を返す。"""
    config = _load_config(project_root)
    problems = []
    unclassified = []
    requirements = _feature_documents(config, project_root, REQUIREMENT, feature)
    designs = _feature_documents(config, project_root, DESIGN, feature)
    if not requirements:
        problems.append(f"feature {feature!r} の要件定義書がありません")
    requirement_sections = _leaf_sections(
        project_root,
        _classify(project_root, requirements, REQUIREMENT, problems, unclassified),
        problems,
    )
    design_sections = _leaf_sections(
        project_root,
        _classify(project_root, designs, DESIGN, problems, unclassified),
        problems,
    )
    return requirement_sections, design_sections, designs, unclassified, problems


def targets(project_root, feature):
    requirement_sections, _, _, unclassified, problems = _population(
        project_root, feature
    )
    return {
        "requirement_section_ids": [s["id"] for s in requirement_sections],
        "unclassified_documents": unclassified,
        "problems": problems,
    }


def _load_referrers(referrers_file, expected):
    try:
        raw = json.loads(Path(referrers_file).read_text(encoding="utf-8"))
    except OSError as exc:
        raise TraceError(
            f"参照元の明細を読めません: {referrers_file}（{exc.strerror or exc!r}）"
        ) from exc
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise TraceError(
            f"参照元の明細が JSON として読めません: {referrers_file}（{exc}）"
        ) from exc
    entries = raw.get("referrers") if isinstance(raw, dict) else None
    if not isinstance(entries, list) or not all(
        isinstance(e, dict)
        and isinstance(e.get("dlid"), str)
        and isinstance(e.get("sites"), list)
        for e in entries
    ):
        raise TraceError(f"参照元の明細に referrers 配列がありません: {referrers_file}")
    table = {entry["dlid"]: entry["sites"] for entry in entries}
    if set(table) != set(expected):
        raise TraceError(
            "参照元の明細の識別子が、要件の節の識別子と一致しません。"
            "targets からやり直してください（"
            f"明細だけにある: {sorted(set(table) - set(expected))}、"
            f"明細に無い: {sorted(set(expected) - set(table))}）"
        )
    return table


def _task_sections(plan):
    found = set()
    for task in plan.get("tasks", []):
        if isinstance(task, dict) and isinstance(task.get("design_section_ids"), list):
            found.update(task["design_section_ids"])
    return found


def report(project_root, feature, referrers_file, plan=None):
    requirement_sections, design_sections, designs, unclassified, problems = (
        _population(project_root, feature)
    )
    table = _load_referrers(referrers_file, [s["id"] for s in requirement_sections])
    design_paths = set(designs)

    links = []
    requirement_omissions = []
    for section in requirement_sections:
        linking = []
        for site in table[section["id"]]:
            if site.get("path") not in design_paths:
                continue
            if site.get("section_id") is None:
                problems.append(
                    f"{site.get('path')}:{site.get('line')} の要件の節 {section['id']} への参照は、"
                    "節の識別子の無い箇所にあり、設計の節を決められません"
                )
                continue
            if site["section_id"] not in linking:
                linking.append(site["section_id"])
        links.append({"requirement_id": section["id"], "design_section_ids": linking})
        if not linking:
            requirement_omissions.append(section)

    design_omissions = None
    plan_omissions = None
    if plan is not None:
        covered = _task_sections(plan)
        design_omissions = [s for s in design_sections if s["id"] not in covered]
        by_id = {s["id"]: s for s in requirement_sections}
        plan_omissions = [
            by_id[link["requirement_id"]]
            for link in links
            if link["design_section_ids"]
            and not covered.intersection(link["design_section_ids"])
        ]

    return {
        "requirement_omissions": requirement_omissions,
        "design_omissions": design_omissions,
        "plan_omissions": plan_omissions,
        "links": links,
        "unclassified_documents": unclassified,
        "problems": problems,
    }


def _emit(payload):
    json.dump(payload, sys.stdout, ensure_ascii=False, sort_keys=True)
    sys.stdout.write("\n")


def run_cli(argv=None):
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("targets", "report"):
        command = sub.add_parser(name)
        command.add_argument("--feature", required=True)
        command.add_argument(
            "--project-root",
            default=None,
            help="プロジェクトルートのパス（省略時: .git/.claude を遡って自動検出）",
        )
        if name == "report":
            command.add_argument("--referrers-file", required=True)
            command.add_argument("--plan-path", default=None)
    args = parser.parse_args(argv)

    try:
        project_root = (
            os.path.abspath(args.project_root)
            if args.project_root
            else find_project_root()
        )
        if args.command == "targets":
            result = targets(project_root, args.feature)
        else:
            plan = load_plan(args.plan_path) if args.plan_path else None
            result = report(project_root, args.feature, args.referrers_file, plan)
    except (TraceError, PlanContractError, RuntimeError) as exc:
        _emit({"status": "error", "errors": [str(exc)]})
        return 1
    _emit({"status": "ok", **result})
    return 0


if __name__ == "__main__":
    raise SystemExit(run_cli())
