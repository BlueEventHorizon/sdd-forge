#!/usr/bin/env python3
"""必須の wrapper が担う文書検索 backend のスキルを、wrapper の外から参照していないことの静的検査。

wrapper は、文書の置き場（`.doc_structure.yaml`）の解決を隠すためにある。検索・DLID の付与と索引の
構築・参照の title の記入・参照元の照会は、置き場の解決を要するので、必ず wrapper を通す。これらの操作を担う backend の
スキル（`BACKEND_SKILLS_BEHIND_WRAPPERS`）の名前が wrapper 以外の SKILL・agent の文面にあると、それを
読んだ AI が wrapper を通らずに backend を直接呼ぶ。エラーにならず、置き場の解決が静かに抜けるため、
名前の不在で構造的に検査する。

置き場の解決を要しない backend のスキル（DLID の解決など）は、wrapper の外から参照してよい。backend の
名前（`doc-link`）そのものは検査しない。規約の本文は `docs/rules/forge_doc_access_principle.md`
「文書検索 backend の必須の wrapper」が持つ。

検査するのは「AI の文脈へ入る文面」である。

- wrapper 以外のスキルのディレクトリにある Markdown（SKILL.md と、SKILL が読む手順文書・転記ブロック）
- `agents/*.md`

backend は doc-link の 1 本である（DES-057 §1）。

実行:
    python3 -m unittest lint.lint_backend_reference_boundary -v
"""

import re
import unittest

from lint import REPO_ROOT

PLUGIN_ROOT = REPO_ROOT / "plugins" / "forge"
SKILLS_ROOT = PLUGIN_ROOT / "skills"
AGENTS_ROOT = PLUGIN_ROOT / "agents"

#: 必須の wrapper（backend のどのスキルを参照してもよいスキル）。
WRAPPER_SKILLS = frozenset(
    (
        "query-db-rules",
        "query-db-specs",
        "update-db-rules",
        "update-db-specs",
        "resolve-db-ids",
        "update-db-links",
        "find-db-referrers",
    )
)

#: wrapper を通して使う backend のスキル。wrapper の外から参照しない。
BACKEND_SKILLS_BEHIND_WRAPPERS = (
    "query-docs",
    "embed-dlid",
    "index-docs",
    "check-links",
    "find-referrers",
)

_PATTERN = re.compile(
    r"(?<![\w-])("
    + "|".join(re.escape(s) for s in BACKEND_SKILLS_BEHIND_WRAPPERS)
    + r")(?![\w-])"
)


def _targets():
    """検査対象の Markdown を列挙する。"""
    for skill_dir in sorted(p for p in SKILLS_ROOT.iterdir() if p.is_dir()):
        if skill_dir.name in WRAPPER_SKILLS:
            continue
        yield from sorted(skill_dir.rglob("*.md"))
    yield from sorted(AGENTS_ROOT.glob("*.md"))


class TestBackendSkillsBehindWrappersAreNotReferenced(unittest.TestCase):
    def test_wrapper_skills_exist(self):
        """wrapper の名前が実在すること（改名で除外が空振りし、検査が素通りするのを防ぐ）。"""
        for skill in WRAPPER_SKILLS:
            self.assertTrue(
                (SKILLS_ROOT / skill / "SKILL.md").is_file(),
                f"wrapper が見つからない: {skill}",
            )

    def test_wrappers_reference_the_backend_skills(self):
        """wrapper の外から参照しないスキルが、実際に wrapper から使われていること（名前の変化で検査が素通りするのを防ぐ）。"""
        texts = "\n".join(
            (SKILLS_ROOT / skill / "SKILL.md").read_text(encoding="utf-8")
            for skill in WRAPPER_SKILLS
        )
        for name in BACKEND_SKILLS_BEHIND_WRAPPERS:
            self.assertIn(
                name, texts, f"wrapper が使っていない backend のスキル: {name}"
            )

    def test_targets_are_found(self):
        """検査対象が 0 件でないこと（配置が変わって検査が素通りするのを防ぐ）。"""
        self.assertTrue(list(_targets()), "検査対象の Markdown が見つからない")

    def test_non_wrapper_markdown_does_not_reference_backend_skills_behind_wrappers(
        self,
    ):
        found = []
        for path in _targets():
            text = path.read_text(encoding="utf-8")
            for lineno, line in enumerate(text.splitlines(), start=1):
                for match in _PATTERN.finditer(line):
                    found.append(
                        f"{path.relative_to(REPO_ROOT)}:{lineno}: {match.group(1)}"
                    )
        self.assertEqual(
            found,
            [],
            "wrapper 以外の SKILL・agent が、wrapper を通して使う backend のスキルを参照している。"
            "検索・DLID の付与と索引の構築・参照の title の記入・参照元の照会は、必須の wrapper を使う:\n"
            + "\n".join(found),
        )


if __name__ == "__main__":
    unittest.main()
