"""リファレンスリンクの定義の書式の検査ロジック。

Markdown 文書を受け取り、違反の一覧を返す関数だけを持つ。どの文書を検査するかは
呼び出し側（`lint_reference_links.py`）が決める。合成した文書での単体テストは
`tests/lint_rules/test_reference_link_rules.py` にある。

本文の `[表示名][ラベル]` に定義が無いことの検査は、`lint/adr_rules.py` の
`undefined_reference_labels` が持つ（ここで同じものを作らない）。
"""

from __future__ import annotations

import re
from pathlib import Path

from lint.adr_rules import strip_code

#: 定義（`[ラベル]: 宛先`）で始まる行に、もう 1 つ定義が続いている。
JOINED_DEFINITIONS_RE = re.compile(r"^\[[^\]]+\]:\s+\S.*\[[^\]]+\]:\s+\S")


def joined_definitions(path: Path) -> list[tuple[int, str]]:
    """1 行に定義が 2 つ以上ある行を `(行番号, 行)` で返す。

    定義の行の間の改行が消えると、2 つの定義が 1 行につながる。つながった行は定義として
    解釈されず、本文として表示され、その定義を使う参照は宛先を失う。
    """
    lines = strip_code(path.read_text(encoding="utf-8")).splitlines()
    return [
        (lineno, line)
        for lineno, line in enumerate(lines, 1)
        if JOINED_DEFINITIONS_RE.match(line)
    ]
