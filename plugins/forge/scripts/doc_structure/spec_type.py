#!/usr/bin/env python3
"""要件定義書・設計書の frontmatter の `spec_type`（文書の種別）を読み、組になる基本の文書を求める。

start-implement の必読の収集が使う。

- 値は `requirement_basic`・`requirement_detail`・`design_basic`・`design_detail` の 4 つである
- 文書と組になる基本の文書（`_basic`）は、同じ feature の、同じ種類（要件定義書か設計書か）の置き場にある
  基本の文書である。置き場と feature は `.doc_structure.yaml` の宣言から求める
- 基本の文書が無い feature もある。無いことは問題ではない。feature の外にある基本の文書（プロジェクト全体の
  基本設計など）は、ここでは求めない。どれを読むかは、計画を立てるときにタスクごとに判断する

CLI を持たない。import して使う。
"""

import re
from pathlib import Path

from resolve_doc_structure import feature_of_path, resolve_files_by_doc_type

#: 文書の種別（置き場の宣言の doc_type）ごとの、基本の文書と詳細の文書の値
SPEC_TYPES = {
    "requirement": ("requirement_basic", "requirement_detail"),
    "design": ("design_basic", "design_detail"),
}
VALUES = {value for pair in SPEC_TYPES.values() for value in pair}

_DELIMITER = "---"
_SPEC_TYPE_RE = re.compile(r"^spec_type:(.*)$")
SPECS_CATEGORY = "specs"


def read_spec_type(path):
    """`(値 | None, 問題 | None)` を返す。値が None で問題も None なら、`spec_type` を持たない文書。

    問題（自然文）は、読めない・frontmatter が閉じていない・値が複数ある・値域に無いとき。
    """
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        return None, f"{path} を読めません（{exc.strerror or exc}）"
    except UnicodeDecodeError:
        return None, f"{path} を UTF-8 として読めません"
    if not lines or lines[0].strip() != _DELIMITER:
        return None, None

    values = []
    for line in lines[1:]:
        if line.strip() == _DELIMITER:
            break
        match = _SPEC_TYPE_RE.match(line)
        if match:
            values.append(match.group(1).strip().strip("\"'"))
    else:
        return None, f"{path} の frontmatter の終端 '---' がありません"

    if not values:
        return None, None
    if len(values) > 1:
        return None, f"{path} の spec_type が {len(values)} 回現れ、値を決められません"
    if values[0] not in VALUES:
        return None, (
            f"{path} の spec_type の値 {values[0]!r} は値域 {sorted(VALUES)} にありません"
        )
    return values[0], None


def basic_documents(config, project_root, path, doc_type):
    """文書 `path`（種類は `doc_type`）と組になる基本の文書のパスを、パスの順で返す。

    `(パスの配列, 問題の配列)` を返す。`path` 自身が基本の文書なら含めない。組になる文書が無ければ
    空の配列を返す（問題にしない）。読めない文書・別の種類の値を持つ文書は、問題に載せる。
    """
    basic = SPEC_TYPES[doc_type][0]
    own = feature_of_path(config, SPECS_CATEGORY, path, project_root)
    if own.get("status") != "ok":
        return [], [f"{path} の feature を求められません: {own.get('message')}"]

    found = []
    problems = []
    for candidate in sorted(
        resolve_files_by_doc_type(config, SPECS_CATEGORY, doc_type, project_root)
    ):
        other = feature_of_path(config, SPECS_CATEGORY, candidate, project_root)
        if other.get("status") != "ok" or other.get("feature") != own.get("feature"):
            continue
        value, problem = read_spec_type(Path(project_root) / candidate)
        if problem:
            problems.append(problem)
        elif value is not None and value not in SPEC_TYPES[doc_type]:
            problems.append(
                f"{candidate} の spec_type {value!r} は、{doc_type} の文書の値ではありません"
            )
        elif value == basic and candidate != path:
            found.append(candidate)
    return found, problems
