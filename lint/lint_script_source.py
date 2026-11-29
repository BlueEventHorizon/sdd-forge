#!/usr/bin/env python3
"""lint: 配布する script のソースが、責務の境界を守っていること。

script を実行せず、ソースの文面と構文木を見る。対象の script ごとに、持ち込んではならない
import・呼び出し・語を検査する。振る舞いの検査は、各 script の単体テスト（`tests/forge/`）にある。

実行:
  python3 -m unittest lint.lint_script_source -v
"""

import ast
import sys
import unittest
from pathlib import Path

from lint import REPO_ROOT

PLUGIN_ROOT = REPO_ROOT / "plugins" / "forge"
DOC_BACKEND = PLUGIN_ROOT / "scripts" / "doc_backend"

ADR_EXCHANGE = PLUGIN_ROOT / "scripts" / "adr" / "adr_exchange.py"
RECORD_REVIEW_BRIEF = (
    PLUGIN_ROOT / "skills" / "consult" / "scripts" / "record_review_brief.py"
)

#: `.doc_structure.yaml` の解釈（resolver の責務）を示す import と関数名
RESOLVER_IMPORTS = ("glob", "fnmatch", "yaml", "os")
RESOLVER_FUNCTIONS = ("parse_config", "expand_globs", "collect_md_files", "is_excluded")


def syntax_tree(path: Path) -> ast.AST:
    return ast.parse(path.read_text(encoding="utf-8"))


def imported_modules(path: Path) -> set[str]:
    """script が import するモジュールの、最上位の名前の集合。"""
    imported: set[str] = set()
    for node in ast.walk(syntax_tree(path)):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    return imported


def defined_functions(path: Path) -> set[str]:
    return {
        node.name
        for node in ast.walk(syntax_tree(path))
        if isinstance(node, ast.FunctionDef)
    }


class NoYamlReimplementationTest(unittest.TestCase):
    """`.doc_structure.yaml` の解釈を自前で持っていないこと（resolver へ委譲）。"""

    def test_no_yaml_parsing_is_reimplemented(self):
        for name in ("prepare_index_input.py",):
            with self.subTest(script=name):
                script = DOC_BACKEND / name
                imported = imported_modules(script)
                for forbidden in RESOLVER_IMPORTS:
                    self.assertNotIn(
                        forbidden,
                        imported,
                        f"resolver の責務を再実装している: {forbidden}",
                    )
                defined = defined_functions(script)
                for forbidden in RESOLVER_FUNCTIONS:
                    self.assertNotIn(
                        forbidden,
                        defined,
                        f"resolver の責務を再実装している: {forbidden}",
                    )


class AdrExchangeSourceTest(unittest.TestCase):
    def test_module_docstring_declares_exit_codes_only_0_1_2(self):
        """3 以上を返さない script は、0 / 1 / 2 だけを宣言する。"""
        text = ADR_EXCHANGE.read_text(encoding="utf-8")
        self.assertIn("## 終了コード", text)
        for code in ("| 0 ", "| 1 ", "| 2 "):
            self.assertIn(code, text)

    def test_no_blanket_exception_catch(self):
        """内部バグを握りつぶさない（COMMON-REQ-002）。"""
        text = ADR_EXCHANGE.read_text(encoding="utf-8")
        self.assertNotIn("except Exception", text)
        self.assertNotIn("except:", text)


class RecordReviewBriefImportsTest(unittest.TestCase):
    def test_script_imports_only_the_standard_library(self):
        modules = set()
        for node in ast.walk(syntax_tree(RECORD_REVIEW_BRIEF)):
            if isinstance(node, ast.Import):
                modules.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                self.assertEqual(node.level, 0, "相対 import がある")
                modules.add((node.module or "").split(".")[0])
        self.assertTrue(modules)
        self.assertLessEqual(
            modules,
            set(sys.stdlib_module_names),
            sorted(modules - set(sys.stdlib_module_names)),
        )

    def test_does_not_touch_sys_path_for_sibling_components(self):
        self.assertNotIn("sys.path", RECORD_REVIEW_BRIEF.read_text(encoding="utf-8"))


class RemovedFilesTest(unittest.TestCase):
    """取り除いた 2 本目の検証経路とテンプレートが、戻っていないこと。"""

    def test_second_path_and_template_are_gone(self):
        base = PLUGIN_ROOT / "skills" / "start-implement"
        self.assertFalse((base / "scripts" / "validate_executor_result.py").exists())
        self.assertFalse((base / "templates" / "executor_result.json").exists())
        self.assertFalse(
            (
                REPO_ROOT
                / "tests"
                / "forge"
                / "start-implement"
                / "test_validate_executor_result.py"
            ).exists()
        )


class RemovedDocDbPathTest(unittest.TestCase):
    """取り除いた doc-db 経路の script が、戻っていないこと（DES-092 §2.1）。"""

    def test_doc_db_scripts_are_gone(self):
        for name in (
            "docdb_client.py",
            "docdb_runtime.py",
            "query_docdb.py",
            "sync_docdb.py",
            "project_documents.py",
            "resolve_backend_order.py",
        ):
            with self.subTest(script=name):
                self.assertFalse((DOC_BACKEND / name).exists(), f"戻っている: {name}")


if __name__ == "__main__":
    unittest.main()
