#!/usr/bin/env python3
"""feature の要件・設計・計画の対応を、要件の節の文書検索の識別子でたどり、漏れを返す CLI。

`/forge:start-design` と `/forge:start-plan` が使う。複数のスキルが同じ処理を使うため、プラグイン直下の
`scripts/plan/` に置く。

要件と設計の対応は、設計書の本文に直接書かれた要件の節の識別子（直書き）だけが持つ。本 CLI は、
全 feature の設計書の本文を字句で読み、直書きを探す。次は直書きとして数えない。

- 見出しの行（行末の識別子は、その節自身のもの）
- frontmatter（文書の識別子）
- リファレンスリンクの定義の行（title の識別子）
- リファレンスリンクのラベル（`[表示名][識別子]` など）。リンクは要件の中身に依拠する参照であり、要件を実現する
  ことの表明ではない。数えると、説明のために参照しただけの要件を、設計に落ちたものと取り違える
- コードブロックの中

直書きは、それを含むもっとも内側の節（設計の節）が受けたものとして数える。

数える節（文書の種別 `spec_type` や、基本と詳細を分けて書いているかによらない）:

- **要件の節**: 要件定義書の、子の見出しを持たない節
- **設計の節**: 設計書の、子の見出しを持たない節

要件定義書には、概要・用語・前提など、要件でない節もある。それらも数え、漏れの候補に出す。候補を読んで、
要件でない節だと確かめて片づけるのは、呼び出し側の AI である。

出力（`plan_omissions` のほかは候補であり、確かめるのは呼び出し側の AI である）:

- `requirement_omissions`: feature の要件の節のうち、どの設計書（全 feature）にも直書きされていないもの。
  要件漏れの候補
- `unsupported_design_sections`: feature の設計の節のうち、要件の節（全 feature）の識別子を 1 つも
  直書きしていないもの。要件の無い設計の候補
- `unknown_identifiers`: feature の設計書に直書きされた識別子のうち、要件定義書の節の識別子ではないもの。
  `reason` は `not_found`（要件定義書と設計書のどこにも無い）か `not_requirement_section`（ある
  が、要件定義書の節ではない）。候補ではなく問題である。要件定義書の節なら、子の見出しを持つ節も、
  要件を指す直書きとして受け付ける
- `design_omissions`: どのタスクの `design_section_ids` にも無い設計の節（`--plan-path` のときだけ）
- `plan_omissions`: 直書きしている設計の節が、どのタスクの `design_section_ids` にも無い要件の節。
  `requirement_omissions` の節は含めない。候補ではなく、計画漏れである（`--plan-path` のときだけ）
- `links`: 要件の節ごとの、直書きしている設計の節の識別子

## 使い方

`report --feature <feature> [--scope-paths <文書> ...] [--plan-path <計画書>] [--project-root <パス>]`

配置から feature が分からない文書は、呼び出し元が対象として確定した `--scope-paths` に
含まれるものだけを検査対象に加える。

## 標準出力

0 のとき `status: ok` の JSON。節は `{"id", "path", "heading"}` で表す。上の出力のほか、
`problems`（漏れの判定を確かにできない事実の自然文。見出しに識別子が無い・
節の外にある直書き・読めない文書など）を持つ。計画書が無いとき、`design_omissions` と
`plan_omissions` は null。

1 のとき `status: error` の JSON。`errors` は自然文の配列。

## 終了コード

| code | 意味                                                                     |
| ---- | ------------------------------------------------------------------------ |
| 0    | 結果を返した（漏れや問題があっても 0）                                   |
| 1    | 区別のないエラー（`.doc_structure.yaml`・計画書を読めない 等）           |
| 2    | 引数を受理できない（`argparse`）                                         |
"""

import argparse
import json
import os
import re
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

SPECS_CATEGORY = "specs"
REQUIREMENT = "requirement"
DESIGN = "design"
NOT_FOUND = "not_found"
NOT_REQUIREMENT_SECTION = "not_requirement_section"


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


def _documents(config, project_root, doc_type):
    return sorted(
        resolve_files_by_doc_type(config, SPECS_CATEGORY, doc_type, project_root)
    )


def _feature_documents(config, project_root, paths, feature, scope_paths):
    found = []
    for path in paths:
        owner = feature_of_path(config, SPECS_CATEGORY, path, project_root)
        if owner["status"] != "ok":
            if path in scope_paths:
                raise TraceError(owner["message"])
            continue
        if owner["feature"] == feature or (
            owner["feature"] is None and path in scope_paths
        ):
            found.append(path)
    return found


class _Texts:
    """読んだ文書の行を持つ。読めない文書は 1 回だけ問題に足す。"""

    def __init__(self, project_root, problems):
        self.root = Path(project_root)
        self.problems = problems
        self.cache = {}

    def lines(self, path):
        if path not in self.cache:
            try:
                self.cache[path] = (
                    (self.root / path).read_text(encoding="utf-8").splitlines()
                )
            except (OSError, UnicodeDecodeError) as exc:
                self.problems.append(f"{path} を読めません（{exc}）")
                self.cache[path] = None
        return self.cache[path]


def _leaf_sections(texts, paths, problems):
    """文書の、子の見出しを持たない節を `{"id", "path", "heading", "start", "end"}` で返す。"""
    found = []
    for path in paths:
        lines = texts.lines(path)
        if lines is None:
            continue
        for section in markdown_sections.leaves(markdown_sections.sections(lines)):
            identifier = section.identifier
            if identifier is None:
                if problems is not None:
                    problems.append(
                        f"{path}:{section.start_line} の見出しに文書検索の識別子がありません: {section.text}"
                    )
                continue
            found.append(
                {
                    "id": identifier,
                    "path": path,
                    "heading": markdown_sections.strip_identifier(section.text),
                    "start": section.start,
                    "end": section.end,
                }
            )
    return found


def _public(section):
    return {key: section[key] for key in ("id", "path", "heading")}


def _section_identifiers(texts, paths):
    """文書の見出しの行末の識別子の集合を返す（子の見出しを持つ節を含む）。"""
    found = set()
    for path in paths:
        lines = texts.lines(path)
        if lines is None:
            continue
        for section in markdown_sections.sections(lines):
            if section.identifier is not None:
                found.add(section.identifier)
    return found


def _known_identifiers(texts, paths):
    """文書の識別子（frontmatter と見出しの行末）の集合を返す。"""
    known = _section_identifiers(texts, paths)
    for path in paths:
        lines = texts.lines(path)
        if lines is None:
            continue
        for line in lines[: markdown_sections.frontmatter_end(lines)]:
            known.update(markdown_sections.IDENTIFIER.findall(line))
    return known


def _mentions(texts, path, problems):
    """設計書の直書きを `(識別子, 行番号, 含む節の識別子)` の並びで返す。"""
    lines = texts.lines(path)
    if lines is None:
        return []
    found = markdown_sections.sections(lines)
    result = []
    reported = set()
    for identifier, index in markdown_sections.direct_identifiers(lines):
        inner = [s for s in found if s.start < index < s.end]
        owner = inner[-1].identifier if inner else None
        if owner is None:
            if index not in reported:
                reported.add(index)
                problems.append(
                    f"{path}:{index + 1} の識別子は、識別子を持つ節の中に無く、設計の節を決められません"
                )
            continue
        result.append((identifier, index + 1, owner))
    return result


def _task_sections(plan):
    found = set()
    for task in plan.get("tasks", []):
        if isinstance(task, dict) and isinstance(task.get("design_section_ids"), list):
            found.update(task["design_section_ids"])
    return found


def report(project_root, feature, plan=None, scope_paths=()):
    config = _load_config(project_root)
    problems = []
    texts = _Texts(project_root, problems)

    all_requirements = _documents(config, project_root, REQUIREMENT)
    all_designs = _documents(config, project_root, DESIGN)
    scope = {
        os.path.relpath(os.path.join(project_root, path), project_root)
        for path in scope_paths
    }
    unknown_paths = scope.difference(all_requirements, all_designs)
    if unknown_paths:
        raise TraceError(
            "検査対象の要件定義書・設計書を特定できません: "
            + ", ".join(sorted(unknown_paths))
        )
    requirements = _feature_documents(
        config, project_root, all_requirements, feature, scope
    )
    designs = _feature_documents(config, project_root, all_designs, feature, scope)
    if not requirements:
        problems.append(f"feature {feature!r} の要件定義書がありません")

    requirement_sections = _leaf_sections(texts, requirements, problems)
    design_sections = _leaf_sections(texts, designs, problems)
    # 要件定義書の節（全 feature。子の見出しを持つ節を含む）
    requirement_ids = _section_identifiers(texts, all_requirements)
    known = _known_identifiers(texts, all_requirements + all_designs)

    feature_designs = set(designs)
    linking = {s["id"]: [] for s in requirement_sections}
    by_design_section = {}
    unknown = []
    for path in all_designs:
        for identifier, line, owner in _mentions(texts, path, problems):
            if identifier in requirement_ids:
                by_design_section.setdefault((path, owner), set()).add(identifier)
                if identifier in linking and owner not in linking[identifier]:
                    linking[identifier].append(owner)
            elif path in feature_designs:
                unknown.append(
                    {
                        "id": identifier,
                        "path": path,
                        "line": line,
                        "reason": NOT_REQUIREMENT_SECTION
                        if identifier in known
                        else NOT_FOUND,
                    }
                )

    links = [
        {"requirement_id": s["id"], "design_section_ids": linking[s["id"]]}
        for s in requirement_sections
    ]
    requirement_omissions = [
        _public(s) for s in requirement_sections if not linking[s["id"]]
    ]
    unsupported = [
        _public(s)
        for s in design_sections
        if not by_design_section.get((s["path"], s["id"]))
    ]

    design_omissions = None
    plan_omissions = None
    if plan is not None:
        covered = _task_sections(plan)
        design_omissions = [
            _public(s) for s in design_sections if s["id"] not in covered
        ]
        by_id = {s["id"]: s for s in requirement_sections}
        plan_omissions = [
            _public(by_id[link["requirement_id"]])
            for link in links
            if link["design_section_ids"]
            and not covered.intersection(link["design_section_ids"])
        ]

    return {
        "requirement_omissions": requirement_omissions,
        "unsupported_design_sections": unsupported,
        "unknown_identifiers": unknown,
        "design_omissions": design_omissions,
        "plan_omissions": plan_omissions,
        "links": links,
        "problems": problems,
    }


def _emit(payload):
    json.dump(payload, sys.stdout, ensure_ascii=False, sort_keys=True)
    sys.stdout.write("\n")


def run_cli(argv=None):
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    command = sub.add_parser("report")
    command.add_argument("--feature", required=True)
    command.add_argument(
        "--project-root",
        default=None,
        help="プロジェクトルートのパス（省略時: .git/.claude を遡って自動検出）",
    )
    command.add_argument("--plan-path", default=None)
    command.add_argument("--scope-paths", nargs="+", default=())
    args = parser.parse_args(argv)

    try:
        project_root = (
            os.path.abspath(args.project_root)
            if args.project_root
            else find_project_root()
        )
        plan = load_plan(args.plan_path) if args.plan_path else None
        result = report(project_root, args.feature, plan, args.scope_paths)
    except (TraceError, PlanContractError, RuntimeError) as exc:
        _emit({"status": "error", "errors": [str(exc)]})
        return 1
    _emit({"status": "ok", **result})
    return 0


if __name__ == "__main__":
    raise SystemExit(run_cli())
