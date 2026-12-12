#!/usr/bin/env python3
"""feature の要件・設計・計画の対応を、要件の節の文書検索の識別子でたどり、漏れの候補を返す CLI。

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

数える節:

- **要件の節**: 要件定義書のうち、`spec_type` が `requirement_detail` の文書の、子の見出しを持たない節
- **詳細設計の節**: 設計書のうち、`spec_type` が `design_detail` の文書の、子の見出しを持たない節

出力（漏れはどれも候補であり、確かめるのは呼び出し側の AI である）:

- `requirement_omissions`: feature の要件の節のうち、どの設計書（全 feature）にも直書きされていないもの。
  設計漏れの候補
- `unsupported_design_sections`: feature の詳細設計の節のうち、要件の節（全 feature）の識別子を 1 つも
  直書きしていないもの。要件の無い設計の候補
- `unknown_identifiers`: feature の設計書に直書きされた識別子のうち、要件の節の識別子ではないもの。
  `reason` は `not_found`（要件定義書と設計書のどこにも無い）か `not_requirement_section`（ある
  が、要件の節ではない）。候補ではなく問題である
- `design_omissions`: どのタスクの `design_section_ids` にも無い詳細設計の節（`--plan-path` のときだけ）
- `plan_omissions`: 直書きしている設計の節が、どのタスクの `design_section_ids` にも無い要件の節。
  `requirement_omissions` の節は含めない（`--plan-path` のときだけ）
- `links`: 要件の節ごとの、直書きしている設計の節の識別子

`spec_type` を持たない文書（移行前の文書）は、数える母集団に入れず、`unclassified_documents` で
返す。黙って漏れに数えたり、黙って外したりしないためである。ただし、その設計書の直書きは数える。

## 使い方

`report --feature <feature> [--plan-path <計画書>] [--project-root <パス>]`

## 標準出力

0 のとき `status: ok` の JSON。節は `{"id", "path", "heading"}` で表す。上の出力のほか、
`unclassified_documents` と `problems`（漏れの判定を確かにできない事実の自然文。見出しに識別子が無い・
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
from spec_type import SPEC_TYPES, read_spec_type  # noqa: E402

SPECS_CATEGORY = "specs"
REQUIREMENT = "requirement"
DESIGN = "design"
# リファレンスリンクの定義の行
DEFINITION_LINE = re.compile(r"^\s{0,3}\[[^\]]+\]:\s")
# リファレンスリンクのラベルの中の識別子（`[表示名][識別子]`・`[識別子][]`・`[識別子]`）
LINK_LABEL = re.compile(r"\[(?:" + markdown_sections.IDENTIFIER.pattern + r")\]")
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


def _documents(config, project_root, doc_type, feature=None):
    """種類が `doc_type` の文書のパスを、パスの順で返す。`feature` があれば、その feature のものだけ。"""
    found = []
    for path in sorted(
        resolve_files_by_doc_type(config, SPECS_CATEGORY, doc_type, project_root)
    ):
        if feature is not None:
            owner = feature_of_path(config, SPECS_CATEGORY, path, project_root)
            if owner.get("status") != "ok" or owner.get("feature") != feature:
                continue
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


def _classify(project_root, paths, doc_type, problems, unclassified):
    """個別の文書（`_detail`）のパスを返す。`spec_type` の無い文書を `unclassified` に足す。"""
    detail = []
    for path in paths:
        value, problem = read_spec_type(Path(project_root) / path)
        if problem:
            problems.append(problem)
        elif value is None:
            if unclassified is not None:
                unclassified.append(path)
        elif value not in SPEC_TYPES[doc_type]:
            problems.append(
                f"{path} の spec_type {value!r} は、{doc_type} の文書の値ではありません"
            )
        elif value == SPEC_TYPES[doc_type][1]:
            detail.append(path)
    return detail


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


def _frontmatter_end(lines):
    """frontmatter の次の行の添字を返す。frontmatter が無ければ 0。"""
    if lines and lines[0].strip() == "---":
        for index in range(1, len(lines)):
            if lines[index].strip() == "---":
                return index + 1
    return 0


def _known_identifiers(texts, paths):
    """文書の識別子（frontmatter と見出しの行末）の集合を返す。"""
    known = set()
    for path in paths:
        lines = texts.lines(path)
        if lines is None:
            continue
        for line in lines[: _frontmatter_end(lines)]:
            known.update(markdown_sections.IDENTIFIER.findall(line))
        for section in markdown_sections.sections(lines):
            if section.identifier is not None:
                known.add(section.identifier)
    return known


def _mentions(texts, path, problems):
    """設計書の直書きを `(識別子, 行番号, 含む節の識別子)` の並びで返す。"""
    lines = texts.lines(path)
    if lines is None:
        return []
    found = markdown_sections.sections(lines)
    heading_lines = {section.start for section in found}
    result = []
    in_fence = False
    for index in range(_frontmatter_end(lines), len(lines)):
        line = lines[index]
        if markdown_sections.FENCE.match(line):
            in_fence = not in_fence
            continue
        if in_fence or index in heading_lines or DEFINITION_LINE.match(line):
            continue
        identifiers = markdown_sections.IDENTIFIER.findall(LINK_LABEL.sub("", line))
        if not identifiers:
            continue
        inner = [s for s in found if s.start < index < s.end]
        owner = inner[-1].identifier if inner else None
        if owner is None:
            problems.append(
                f"{path}:{index + 1} の識別子は、識別子を持つ節の中に無く、設計の節を決められません"
            )
            continue
        for identifier in identifiers:
            result.append((identifier, index + 1, owner))
    return result


def _task_sections(plan):
    found = set()
    for task in plan.get("tasks", []):
        if isinstance(task, dict) and isinstance(task.get("design_section_ids"), list):
            found.update(task["design_section_ids"])
    return found


def report(project_root, feature, plan=None):
    config = _load_config(project_root)
    problems = []
    unclassified = []
    texts = _Texts(project_root, problems)

    all_requirements = _documents(config, project_root, REQUIREMENT)
    all_designs = _documents(config, project_root, DESIGN)
    requirements = _documents(config, project_root, REQUIREMENT, feature)
    designs = _documents(config, project_root, DESIGN, feature)
    if not requirements:
        problems.append(f"feature {feature!r} の要件定義書がありません")

    requirement_sections = _leaf_sections(
        texts,
        _classify(project_root, requirements, REQUIREMENT, problems, unclassified),
        problems,
    )
    design_sections = _leaf_sections(
        texts,
        _classify(project_root, designs, DESIGN, problems, unclassified),
        problems,
    )
    # 要件の節（全 feature）。feature の外の文書の問題は報告しない
    requirement_ids = {
        s["id"]
        for s in _leaf_sections(
            texts,
            _classify(project_root, all_requirements, REQUIREMENT, [], None),
            None,
        )
    }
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
        "unclassified_documents": unclassified,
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
    args = parser.parse_args(argv)

    try:
        project_root = (
            os.path.abspath(args.project_root)
            if args.project_root
            else find_project_root()
        )
        plan = load_plan(args.plan_path) if args.plan_path else None
        result = report(project_root, args.feature, plan)
    except (TraceError, PlanContractError, RuntimeError) as exc:
        _emit({"status": "error", "errors": [str(exc)]})
        return 1
    _emit({"status": "ok", **result})
    return 0


if __name__ == "__main__":
    raise SystemExit(run_cli())
