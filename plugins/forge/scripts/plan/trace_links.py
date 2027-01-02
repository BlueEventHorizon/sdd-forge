#!/usr/bin/env python3
"""要件・設計・計画の対応を検査し、漏れと、見直す対応を返す CLI。

`/forge:start-design`・`/forge:start-plan`・`/forge:update-db-specs` が使う。複数のスキルが同じ処理を
使うため、プラグイン直下の `scripts/plan/` に置く（DES-102「対応の検査」）。文書の置き場と feature の解決、
一覧の書き出し、結果ファイルの読み込みと検査・後始末の関数は、`/forge:migrate-satisfies` と
`/forge:start-implement` の script も import して使う。

要件と設計の対応は、設計の節が持つ充足の宣言（その節が満たす要件の節の識別子の並び）だけが持つ。
宣言・見出し・本文の識別子は doc-link が読む。本 CLI は、要件定義書と設計書の本文を読まず、doc-link が
返した 2 つの結果ファイルから判定する。識別子の書式は解釈せず、文字列として比べるだけである。

## 使い方

1. `documents --output <ファイル>`: 調べる文書（宣言された置き場の、全 feature の要件定義書と設計書）の
   パスを、JSON 配列で書き出す。出力は `{"status": "ok", "documents_file": <ファイル>}`
2. AI が、そのファイルを `--documents-file` に渡して、doc-link の `check-satisfies` と `list-sections` を呼ぶ
3. `report (--feature <feature> [--scope-paths <文書> ...] | --all) --documents-file <1 のファイル>
   --satisfies <check-satisfies の detail_path> --sections <list-sections の detail_path>
   [--plan-path <計画書>]`

どちらも `--project-root <パス>` を受け取る（省略時は現在のディレクトリ）。

`--feature` のとき、配置から feature が分からない文書は、呼び出し元が対象として確定した
`--scope-paths` に含まれるものだけを対象に加える。別の feature の文書は加えない。`--all` のときは、
置き場にあるすべての文書が対象である。

## report の出力（終了コード 0）

節は `{"id", "path", "heading"}` で表す。漏れと見直しに数えるのは、対象の文書の節だけである。それを
満たす側・指す側の節は、全 feature の設計書から集める。

- `migration_required`: 対象の設計書か、対象の要件の節を指す設計書で、直書き（本文に直接書かれた
  識別子）が残るもののパス。空でなければ、次の 4 つの漏れは null である
- `requirement_omissions`: どの設計の節にも満たされていない、子を持たない要件の節（要件漏れの候補）
- `unsupported_design_sections`: 宣言を持たない、子を持たない設計の節（要件の無い設計の候補）
- `design_omissions`: どのタスクの `design_section_ids` にも無い、子を持たない設計の節（設計漏れの
  候補）。`--plan-path` が無ければ null
- `plan_omissions`: 満たす設計の節が、どれもタスクに受けられていない要件の節（計画漏れ）。
  `requirement_omissions` の節は含めない。`--plan-path` が無ければ null
- `reviews`: 対象の設計の節が持つ、見直す対応。`{"design_section": <節>, "requirement_section": <節>,
  "reason"}` で表す。`reason` は `changed`（確かめた後に要件が変わった）か `unconfirmed`（確認の記録が
  無い）である。`migration_required` があっても返す

概要・用語など、要件でない節も候補に出す。候補を読んで片づけるのは、呼び出し側の AI である。
確認の記録の無い対応も、対応として漏れの判定に数える。

判定を終えたら、`--documents-file` と 2 つの結果ファイルを消す。

## エラー（終了コード 1）

`{"status": "error", "errors": [自然文, ...]}` を返す。見つけた誤りをすべて載せ、渡されたファイルは
どれも消さない。入力を読めないときのほか、次のときも、判定せずにこれを返す。

- 対象の文書が、結果のどちらかに現れない、または調べられなかった文書に入っている
- 充足の宣言に誤りがある
- 設計書の宣言が、要件定義書の節でないものを指している
- 確認の記録のある宣言が、子を持つ設計の節にある
- 対象の文書に、識別子の無い見出しがある

## 終了コード

| code | 意味                                 |
| ---- | ------------------------------------ |
| 0    | 完了した（漏れや見直しがあっても 0） |
| 1    | 区別のないエラー                     |
| 2    | 引数を受理できない（`argparse`）     |
"""

import argparse
import json
import os
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_SCRIPTS / "plan"))
sys.path.insert(0, str(_SCRIPTS / "doc_structure"))
from plan_contract import PlanContractError, load_plan  # noqa: E402
from resolve_doc_structure import (  # noqa: E402
    feature_of_path,
    find_project_root,
    load_doc_structure,
    resolve_files_by_doc_type,
    validate_doc_structure,
)

SPECS_CATEGORY = "specs"
REQUIREMENT = "requirement"
DESIGN = "design"
CHANGED = "changed"
UNCONFIRMED = "unconfirmed"

#: 受け取るファイルの、使う項目の形。dict は object、1 要素の list は配列、tuple は許す型を表す。
ID_OR_NONE = (str, type(None))
_UNEXAMINED = [{"requested": (str,), "message": (str,)}]
DOCUMENTS_SHAPE = [(str,)]
SATISFIES_SHAPE = {
    "documents": [
        {
            "path": (str,),
            "requested": [(str,)],
            "sections": [
                {
                    "section_id": ID_OR_NONE,
                    "heading": (str,),
                    "start_line": (int,),
                    "is_leaf": (bool,),
                    "satisfies": [(str,)],
                }
            ],
        }
    ],
    "changed": [{"section_id": ID_OR_NONE, "path": (str,), "target": (str,)}],
    "unconfirmed": [{"section_id": ID_OR_NONE, "path": (str,), "target": (str,)}],
    "errors": [
        {
            "section_id": ID_OR_NONE,
            "path": (str,),
            "line": (int,),
            "dlid": ID_OR_NONE,
            "message": (str,),
        }
    ],
    "unexamined_documents": _UNEXAMINED,
}
SECTIONS_SHAPE = {
    "documents": [
        {
            "requested": [(str,)],
            "direct_mentions": [{"dlid": (str,)}],
        }
    ],
    "unexamined_documents": _UNEXAMINED,
}
PLAN_SHAPE = {"tasks": [{"design_section_ids": [(str,)]}]}


class TraceError(Exception):
    """結果を返せないエラー。`errors` に、起きた誤りをすべて持つ。"""

    def __init__(self, *errors):
        super().__init__("\n".join(errors))
        self.errors = list(errors)


def load_config(project_root):
    try:
        config, raw_content = load_doc_structure(project_root)
    except (OSError, UnicodeDecodeError) as exc:
        raise TraceError(str(exc)) from exc
    validation = validate_doc_structure(config, raw_content)
    if not validation.get("valid"):
        raise TraceError(f".doc_structure.yaml が不正です: {validation.get('error')}")
    return config


def documents_of_type(config, project_root, doc_type):
    return sorted(
        resolve_files_by_doc_type(config, SPECS_CATEGORY, doc_type, project_root)
    )


def feature_documents(config, project_root, paths, feature, scope_paths, errors):
    found = []
    for path in paths:
        owner = feature_of_path(config, SPECS_CATEGORY, path, project_root)
        if owner["status"] != "ok":
            if path in scope_paths:
                errors.append(owner["message"])
            continue
        if owner["feature"] == feature or (
            owner["feature"] is None and path in scope_paths
        ):
            found.append(path)
    return found


def _shape_errors(value, shape, where):
    """`value` が `shape` の項目を持つかを確かめ、足りないものを自然文の並びで返す。"""
    if isinstance(shape, dict):
        if not isinstance(value, dict):
            return [f"{where} が object ではありません"]
        found = []
        for key, inner in shape.items():
            if key not in value:
                found.append(f"{where} に項目 {key} がありません")
            else:
                found.extend(_shape_errors(value[key], inner, f"{where} の {key}"))
        return found
    if isinstance(shape, list):
        if not isinstance(value, list):
            return [f"{where} が配列ではありません"]
        return [
            error
            for index, item in enumerate(value)
            for error in _shape_errors(item, shape[0], f"{where}[{index}]")
        ]
    return [] if isinstance(value, shape) else [f"{where} の値の型が違います"]


def read_json(path, shape, errors):
    """渡されたファイルを読む。読めない・形が違うときは `errors` に足して None を返す。"""
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        errors.append(f"{path} を JSON として読めません: {exc}")
        return None
    found = _shape_errors(value, shape, str(path))
    errors.extend(found)
    return None if found else value


def _read_plan(plan_path, errors):
    try:
        plan = load_plan(plan_path)
    except (PlanContractError, UnicodeDecodeError) as exc:
        errors.append(str(exc))
        return None
    found = _shape_errors(plan, PLAN_SHAPE, str(plan_path))
    errors.extend(found)
    return None if found else plan


def by_requested(result):
    """結果の文書を、それを指した値（documents が書いたパス）で引けるようにする。"""
    return {
        value: document
        for document in result["documents"]
        for value in document["requested"]
    }


def declaration_errors(satisfies):
    """対応の照会が返した、充足の宣言の誤りを、自然文の並びで返す。"""
    return [
        f"{item['path']}:{item['line']} の充足の宣言に誤りがあります: {item['message']}"
        for item in satisfies["errors"]
    ]


def coverage_errors(declared, listed, results):
    """宣言された文書のうち、一覧か結果に無いものと、調べられなかったものを返す。"""
    errors = [
        f"{path} は、調べる文書の一覧にありません。一覧を書き出す所からやり直してください"
        for path in declared
        if path not in listed
    ]
    errors.extend(
        f"{path} は、宣言された置き場の要件定義書・設計書ではありません。"
        "一覧を書き出す所からやり直してください"
        for path in listed
        if path not in declared
    )
    for label, result in results:
        unexamined = {item["requested"] for item in result["unexamined_documents"]}
        errors.extend(
            f"{item['requested']} は、{label}で調べられませんでした: {item['message']}"
            for item in result["unexamined_documents"]
        )
        examined = by_requested(result)
        errors.extend(
            f"{path} が、{label}の結果にありません"
            for path in listed
            if path not in examined and path not in unexamined
        )
    return errors


def _sections(documents, paths):
    """文書の節を、`{"id", "path", "heading", ...}` の並びで返す。結果に無い文書は飛ばす。

    `key` は、`changed`・`unconfirmed`・`errors` の要素と突き合わせるための、結果の中での節の位置である。
    """
    return [
        {
            "id": section["section_id"],
            "path": path,
            "heading": section["heading"],
            "line": section["start_line"],
            "leaf": section["is_leaf"],
            "satisfies": list(dict.fromkeys(section["satisfies"])),
            "key": (documents[path]["path"], section["section_id"]),
        }
        for path in paths
        if path in documents
        for section in documents[path]["sections"]
    ]


def _targets(items, field="target"):
    return {((item["path"], item["section_id"]), item[field]) for item in items}


def _where(section):
    return f"{section['path']}:{section['line']}（{section['heading']}）"


def _pairs(section):
    return [((section["key"], target), target) for target in section["satisfies"]]


def _recorded_parent_errors(satisfies, designs):
    """子を持つ設計の節にある、確認の記録のある宣言を返す。

    記録の有無は結果に直接は無い。宣言にあって、`unconfirmed` にも `errors` にも無いものが、記録の
    ある宣言である。記録の無い宣言が親の節にあるのは、移行の途中の正しい状態なので、誤りにしない。
    """
    excluded = _targets(satisfies["unconfirmed"]) | _targets(
        satisfies["errors"], "dlid"
    )
    errors = []
    for section in designs:
        recorded = [target for pair, target in _pairs(section) if pair not in excluded]
        if recorded and not section["leaf"]:
            errors.append(
                f"{_where(section)} は子の見出しを持つ節ですが、確認の記録のある充足の宣言があります: "
                + ", ".join(recorded)
            )
    return errors


def _target_errors(satisfies, designs, requirement_by_id):
    """要件定義書の節でないものを指す、設計書の宣言を返す。`errors` に載ったものは重ねない。"""
    reported = _targets(satisfies["errors"], "dlid")
    return [
        f"{_where(section)} の充足の宣言が、要件定義書の節でないものを指しています: {target}"
        for section in designs
        for pair, target in _pairs(section)
        if pair not in reported and target not in requirement_by_id
    ]


def _unmatched_errors(satisfies, sections):
    """見直す対応のうち、節の宣言と突き合わせられないものを返す。黙って落とすと、見直しが漏れる。"""
    known = {pair for section in sections for pair, _ in _pairs(section)}
    reviews = _targets(satisfies["changed"]) | _targets(satisfies["unconfirmed"])
    return [
        f"{path} の節 {section_id} の見直す対応 {target} が、対応の照会の結果の節にありません"
        for (path, section_id), target in sorted(reviews - known, key=str)
    ]


def _public(section):
    return {key: section[key] for key in ("id", "path", "heading")}


def _task_sections(plan):
    found = set()
    for task in plan["tasks"]:
        found.update(task["design_section_ids"])
    return found


def _reviews(satisfies, designs, requirement_by_id):
    changed = _targets(satisfies["changed"])
    unconfirmed = _targets(satisfies["unconfirmed"])
    found = []
    for section in designs:
        for pair, target in _pairs(section):
            if pair in changed:
                reason = CHANGED
            elif pair in unconfirmed:
                reason = UNCONFIRMED
            else:
                continue
            found.append(
                {
                    "design_section": _public(section),
                    "requirement_section": _public(requirement_by_id[target]),
                    "reason": reason,
                }
            )
    return found


def _migration_required(mentions, all_designs, designs, requirement_ids):
    """直書きが残る設計書のうち、対象の漏れの判定に関わるもののパスを返す。"""
    return [
        path
        for path in all_designs
        if any(
            path in designs or mention["dlid"] in requirement_ids
            for mention in mentions[path]["direct_mentions"]
        )
    ]


def _omissions(requirements, designs, all_designs, plan):
    """4 つの漏れを返す。"""
    satisfying = {}
    for section in all_designs:
        for target in section["satisfies"]:
            satisfying.setdefault(target, set()).add(section["id"])
    requirement_leaves = [s for s in requirements if s["leaf"]]
    design_leaves = [s for s in designs if s["leaf"]]

    design_omissions = None
    plan_omissions = None
    if plan is not None:
        covered = _task_sections(plan)
        design_omissions = [_public(s) for s in design_leaves if s["id"] not in covered]
        plan_omissions = [
            _public(s)
            for s in requirements
            if s["id"] in satisfying and not covered.intersection(satisfying[s["id"]])
        ]
    return {
        "requirement_omissions": [
            _public(s) for s in requirement_leaves if s["id"] not in satisfying
        ],
        "unsupported_design_sections": [
            _public(s) for s in design_leaves if not s["satisfies"]
        ],
        "design_omissions": design_omissions,
        "plan_omissions": plan_omissions,
    }


def write_documents(project_root, output, doc_types=(REQUIREMENT, DESIGN)):
    """宣言された置き場の、`doc_types` の文書のパスの JSON 配列を `output` に書く。"""
    config = load_config(project_root)
    paths = [
        path
        for doc_type in doc_types
        for path in documents_of_type(config, project_root, doc_type)
    ]
    if not paths:
        raise TraceError(
            f"宣言された置き場に、調べる文書がありません（種別: {', '.join(doc_types)}）"
        )
    target = Path(output)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(paths, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    except OSError as exc:
        raise TraceError(f"{output} に書けません: {exc}") from exc
    return {"documents_file": str(output)}


def report(
    project_root,
    feature,
    documents_file,
    satisfies_file,
    sections_file,
    plan_path=None,
    scope_paths=(),
):
    """対応を検査する。`feature` が None なら、置き場にあるすべての文書を対象にする。"""
    errors = []
    config = load_config(project_root)
    all_requirements = documents_of_type(config, project_root, REQUIREMENT)
    all_designs = documents_of_type(config, project_root, DESIGN)

    if feature is None:
        requirements, designs = all_requirements, all_designs
    else:
        scope = {
            os.path.relpath(os.path.join(project_root, path), project_root)
            for path in scope_paths
        }
        errors.extend(
            f"検査対象の要件定義書・設計書を特定できません: {path}"
            for path in sorted(scope.difference(all_requirements, all_designs))
        )
        requirements = feature_documents(
            config, project_root, all_requirements, feature, scope, errors
        )
        designs = feature_documents(
            config, project_root, all_designs, feature, scope, errors
        )
        if not requirements and not designs:
            errors.append(
                f"feature {feature!r} の要件定義書も設計書もありません。feature の指定を確かめてください"
            )

    listed = read_json(documents_file, DOCUMENTS_SHAPE, errors)
    satisfies = read_json(satisfies_file, SATISFIES_SHAPE, errors)
    sections = read_json(sections_file, SECTIONS_SHAPE, errors)
    plan = _read_plan(plan_path, errors) if plan_path else None
    if listed is None or satisfies is None or sections is None:
        raise TraceError(*errors)

    errors.extend(declaration_errors(satisfies))
    missing = coverage_errors(
        [*all_requirements, *all_designs],
        listed,
        (("対応の照会", satisfies), ("節の照会", sections)),
    )
    errors.extend(missing)

    documents = by_requested(satisfies)
    requirement_sections = _sections(documents, requirements)
    design_sections = _sections(documents, designs)
    all_requirement_sections = _sections(documents, all_requirements)
    all_design_sections = _sections(documents, all_designs)
    requirement_by_id = {
        s["id"]: s for s in all_requirement_sections if s["id"] is not None
    }
    errors.extend(_recorded_parent_errors(satisfies, all_design_sections))
    if not missing:
        # 文書が欠けた結果では、宣言の指す先が要件の節かどうかが決まらない
        errors.extend(_target_errors(satisfies, all_design_sections, requirement_by_id))
        errors.extend(
            _unmatched_errors(satisfies, all_requirement_sections + all_design_sections)
        )
    errors.extend(
        f"{s['path']}:{s['line']} の見出しに文書検索の識別子がありません: {s['heading']}"
        for s in requirement_sections + design_sections
        if s["id"] is None
    )
    if errors:
        raise TraceError(*errors)

    migration_required = _migration_required(
        by_requested(sections),
        all_designs,
        set(designs),
        {s["id"] for s in requirement_sections},
    )
    omissions = _omissions(
        requirement_sections, design_sections, all_design_sections, plan
    )
    if migration_required:
        omissions = dict.fromkeys(omissions)
    return {
        "migration_required": migration_required,
        **omissions,
        "reviews": _reviews(satisfies, design_sections, requirement_by_id),
    }


def remove_inputs(paths, done="判定は終わりました"):
    """読み終えたファイルを消す。`done` は、消せなかったときに示す、そこまでに終わったこと。"""
    for path in paths:
        try:
            Path(path).unlink()
        except OSError as exc:
            raise TraceError(f"{done}が、{path} を消せません: {exc}") from exc


def emit(payload):
    json.dump(payload, sys.stdout, ensure_ascii=False, sort_keys=True)
    sys.stdout.write("\n")


def _parser():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)

    documents = sub.add_parser("documents")
    documents.add_argument("--output", required=True)

    command = sub.add_parser("report")
    target = command.add_mutually_exclusive_group(required=True)
    target.add_argument("--feature")
    target.add_argument("--all", action="store_true")
    command.add_argument("--scope-paths", nargs="+", default=())
    command.add_argument("--documents-file", required=True)
    command.add_argument("--satisfies", required=True)
    command.add_argument("--sections", required=True)
    command.add_argument("--plan-path", default=None)

    for each in (documents, command):
        each.add_argument(
            "--project-root",
            default=None,
            help="プロジェクトルートのパス（省略時: 現在のディレクトリ）",
        )
    return parser


def run_cli(argv=None):
    parser = _parser()
    args = parser.parse_args(argv)
    if args.command == "report" and args.all and args.scope_paths:
        parser.error("--scope-paths は --feature と併用する")

    project_root = (
        os.path.abspath(args.project_root) if args.project_root else find_project_root()
    )
    try:
        if args.command == "documents":
            result = write_documents(project_root, args.output)
        else:
            result = report(
                project_root,
                None if args.all else args.feature,
                args.documents_file,
                args.satisfies,
                args.sections,
                args.plan_path,
                args.scope_paths,
            )
            remove_inputs((args.documents_file, args.satisfies, args.sections))
    except TraceError as exc:
        emit({"status": "error", "errors": exc.errors})
        return 1
    emit({"status": "ok", **result})
    return 0


if __name__ == "__main__":
    raise SystemExit(run_cli())
