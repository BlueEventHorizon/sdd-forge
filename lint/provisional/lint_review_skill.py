"""lint（暫定）: review の SKILL.md と request_guide.md の文面。

レビューを終えるどの経路でも作業フォルダを消すこと、頼み直しと書き直しが 1 回だけであること、
修正を戻すのに git checkout・git restore・git stash を使わないことの記述と、旧い仕組みの語・
本リポジトリの内部の文書への参照が無いことを、文字列の有無で確かめる。

SKILL.md に書かれた script の呼び方を実際に実行する検査は、
`tests/forge/review/test_review_skill_contract.py`（契約テスト）にある。

実行:
  python3 -m unittest lint.provisional.lint_review_skill -v
"""

import re
import unittest

from lint import REPO_ROOT

SKILL_DIR = REPO_ROOT / "plugins" / "forge" / "skills" / "review"
SKILL_PATH = SKILL_DIR / "SKILL.md"
GUIDE_PATH = SKILL_DIR / "docs" / "request_guide.md"

OLD_WORDS = (
    "forge:reviewer",
    "forge:evaluator",
    "evaluator",
    "agent-review",
    "retains_context",
    "disposition",
    "severity",
    "roster",
    "review_id",
    "round_number",
    "ラウンド",
    "持ち分",
    "単位",
    "重要度",
    "重大度",
    "🔴",
    "🟡",
    "🟢",
)

INTERNAL_REFERENCE = re.compile(
    r"\b(?:REQ|DES|ADR|FNC|TASK)-\d+|docs/(?:specs|rules)/|\bdl-[0-9a-z]{6}\b"
)

# 文書自身の識別子（frontmatter と見出しの行末）。ほかの文書への参照ではない
OWN_ID = re.compile(r"(?m)^doc_link_id: \S+$|(?<=\S)<!-- dl-[0-9a-z]{6} -->$")


def _section(text, heading):
    """``heading`` の節を、次の同じ段以上の見出しの手前まで返す。"""
    begin = text.index(heading)
    level = len(heading) - len(heading.lstrip("#"))
    following = re.search(rf"(?m)^#{{1,{level}}} ", text[begin + len(heading) :])
    end = begin + len(heading) + following.start() if following else len(text)
    return text[begin:end]


class ReviewSkillTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = SKILL_PATH.read_text(encoding="utf-8")
        cls.guide = GUIDE_PATH.read_text(encoding="utf-8")

    # --- 終わり方 ---

    def test_every_route_goes_through_the_ending_that_deletes_the_work_folder(self):
        ending = _section(self.text, "## 終わり方")
        self.assertIn("どの経路で終わるときも、この節を通る", ending)
        self.assertIn("報告した後に、作業フォルダを消す", ending)
        # 消すコマンドは、この節だけが持つ
        self.assertEqual(self.text.count('review_work.py" end'), 1)
        self.assertIn('review_work.py" end', ending)
        # 途中で止まる経路も、この節に従う
        self.assertRegex(
            _section(self.text, "## 手順"),
            r"「止まる」と書いた所では、.*「終わり方」の節に従って終える",
        )

    def test_failure_is_not_reported_as_no_findings(self):
        ending = _section(self.text, "## 終わり方")
        self.assertIn("レビューが成立しなかったことを先頭に書く", ending)
        self.assertIn("所見なしや承認とは書かない", ending)

    # --- 頼み直しと書き直し ---

    def test_asking_again_and_rewriting_happen_only_once(self):
        step = _section(self.text, "### 9. ")
        self.assertIn("1 回だけ頼み直す", step)
        self.assertIn("書き直しを 1 回だけ頼む", step)
        self.assertIn("それぞれ 1 回の依頼につき 1 回だけである", step)

    # --- 編集を戻す ---

    def test_does_not_revert_with_git(self):
        section = _section(self.text, "## 自分の編集を戻す")
        self.assertIn(
            "修正を戻すために、`git checkout`・`git restore`・`git stash` を使わない",
            section,
        )
        for command in ("git checkout", "git restore", "git stash"):
            self.assertEqual(self.text.count(command), 1, command)

    # --- 許可するツール ---

    def test_allowed_tools(self):
        head = self.text.split("---", 2)[1]
        line = re.search(r"(?m)^allowed-tools: (.*)$", head).group(1)
        tools = {tool.strip() for tool in line.split(",")}
        self.assertNotIn("Agent", tools)
        self.assertIn("SendMessage", tools)
        body = self.text.split("---", 2)[2]
        for name in (t.removeprefix("mcp__crosstalk__") for t in tools if "__" in t):
            self.assertIn(f"`{name}`", body, "許可したツールを手順が使っていない")

    # --- 残さないもの ---

    def test_old_mechanism_is_gone(self):
        text = self.text.replace("バックグラウンド", "")
        found = [word for word in OLD_WORDS if word in text]
        self.assertEqual(found, [])

    def test_does_not_refer_to_internal_documents(self):
        for path, text in ((SKILL_PATH, self.text), (GUIDE_PATH, self.guide)):
            found = INTERNAL_REFERENCE.findall(OWN_ID.sub("", text))
            self.assertEqual(found, [], path.name)

    def test_guide_has_no_placeholder_that_is_never_replaced(self):
        """Read される文書の中では、プレースホルダが置換されない。"""
        self.assertNotIn("${CLAUDE_", self.guide)


if __name__ == "__main__":
    unittest.main()
