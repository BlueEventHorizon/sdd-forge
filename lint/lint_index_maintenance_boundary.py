#!/usr/bin/env python3
"""索引整備の入口が `update-db-*` に一本化されていることの静的検査。

REQ-036 FNC-002 は query wrapper が索引の整備の手順を持たないことを定め、DES-092 §4.4 は
未整備時の整備を `update-db-*` への委譲で行うと定める。query 側に索引入力準備の wrapper が
あると、索引を整備する経路が 2 つになる。エラーにならないため、ファイルの有無で構造的に検査する。

また、DES-092 §4.6 は、母集団を所有しない forge が対象文書の件数を数えないことを定める。
query 側に件数を数える wrapper（`count_documents.py` 等）が置かれていないことも、ここで検査する。

**本ファイルの主題は「ファイル構成」である [MANDATORY]**。SKILL.md 本文が何を書いている / 書いて
いないかという記述内容の契約は `provisional/lint_link_contract.py` が持つ。

実行:
    python3 -m unittest lint.lint_index_maintenance_boundary -v
"""

import unittest
from lint import REPO_ROOT

SKILLS_ROOT = REPO_ROOT / "plugins" / "forge" / "skills"

QUERY_SKILLS = ("query-db-rules", "query-db-specs")
UPDATE_SKILLS = ("update-db-rules", "update-db-specs")

#: 索引整備を担う wrapper。query 側に存在してはならない。
MAINTENANCE_WRAPPERS = ("prepare_index_input.py",)

#: 取り除いた wrapper。どの SKILL にも戻ってはならない（doc-db 経路の同期・検索、件数の算出）。
REMOVED_WRAPPERS = ("sync_documents.py", "query_documents.py", "count_documents.py")


class TestQuerySkillsHaveNoMaintenanceWrappers(unittest.TestCase):
    def test_query_skills_do_not_own_maintenance_wrappers(self):
        for skill in QUERY_SKILLS:
            for wrapper in MAINTENANCE_WRAPPERS:
                path = SKILLS_ROOT / skill / "scripts" / wrapper
                self.assertFalse(
                    path.is_file(),
                    f"{skill} に索引整備の wrapper が存在する: {wrapper}。"
                    "整備は update-db-* へ委譲する（DES-092 §4.4）",
                )

    def test_update_skills_own_maintenance_wrappers(self):
        for skill in UPDATE_SKILLS:
            for wrapper in MAINTENANCE_WRAPPERS:
                path = SKILLS_ROOT / skill / "scripts" / wrapper
                self.assertTrue(
                    path.is_file(),
                    f"{skill} に索引整備の wrapper が無い: {wrapper}",
                )


class TestRemovedWrappersStayRemoved(unittest.TestCase):
    def test_removed_wrappers_do_not_exist_in_any_wrapper_skill(self):
        for skill in QUERY_SKILLS + UPDATE_SKILLS:
            for wrapper in REMOVED_WRAPPERS:
                path = SKILLS_ROOT / skill / "scripts" / wrapper
                self.assertFalse(
                    path.exists(),
                    f"{skill} に取り除いた wrapper が戻っている: {wrapper}（DES-092 §2.1・§4.6）",
                )


if __name__ == "__main__":
    unittest.main()
