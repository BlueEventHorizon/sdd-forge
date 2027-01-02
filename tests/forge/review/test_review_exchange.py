"""依頼から結果の受け取りまでが、要件（REQ-045）のとおりに進むことを確かめる。

`/forge:review` と常駐レビュアーが呼ぶ順に、実際の script をつなぐ。
"""

import json
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests import REPO_ROOT

PLUGIN = REPO_ROOT / "plugins/forge"
SHARED = PLUGIN / "scripts/review"
GUIDE = PLUGIN / "skills/review/docs/request_guide.md"


def finding(**changes):
    return {
        "level": "critical",
        "location": ["/p/docs/a.md:12"],
        "problem": "保存期間が 2 か所で違う",
        "scenario": "設計する人が片方だけを読む",
        "impact": "誤った期間で実装される",
        "evidence": "12 行は 30 日、40 行は 90 日",
        "fix": "どちらかにそろえる",
        **changes,
    }


DECLARATION = """# doc_structure_version: 3.0
rules:
  root_dirs:
    - foo/
  doc_types_map:
    foo/: rule
specs:
  root_dirs:
    - "bar/**/design/"
    - "bar/**/plan/"
  doc_types_map:
    "bar/**/design/": design
    "bar/**/plan/": plan
  patterns:
    exclude: ["plan"]
"""


def without(value, name):
    return {key: item for key, item in value.items() if key != name}


class ReviewExchangeTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "my project"
        self.root.mkdir()
        self.write("docs/設計.md", "v1")
        self.git("init", "-b", "main")
        self.commit()
        self.git("checkout", "-b", "feature")
        self.write("src/login.py", "x = 1")
        self.commit()
        self.write("docs/設計.md", "v2")

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return str(path)

    def git(self, *args):
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
        command = ["git", "-C", str(self.root), *identity, *args]
        subprocess.run(command, check=True, capture_output=True)

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-m", "c")

    def script(self, name, *args, stdin="", code=0):
        done = subprocess.run(
            [sys.executable, str(SHARED / name), *map(str, args)],
            input=stdin,
            capture_output=True,
            encoding="utf-8",
        )
        self.assertEqual(done.returncode, code, done.stdout + done.stderr)
        return json.loads(done.stdout)

    def publish(self, *options, target="設計書", backend="claude", code=0):
        if "--review-id" not in options:
            options += ("--target-file", self.write(".temp/t.txt", target))
        common = ("--backend", backend, "--guide", GUIDE)
        return self.script(
            "publish_request.py", self.root, *common, *options, code=code
        )

    def request(self, *args, **options):
        published = self.publish(*args, **options)
        return json.loads(Path(published["request_path"]).read_text(encoding="utf-8"))

    def reply(self, published, findings, unverified=(), code=0):
        """レビュアーとして、依頼に書かれたコマンドで結果を渡す。"""
        request = json.loads(
            Path(published["request_path"]).read_text(encoding="utf-8")
        )
        name, *args = shlex.split(request["submission"]["finish"])[1:]
        result = {"findings": findings, "unverified": list(unverified)}
        return self.script(Path(name).name, *args, stdin=json.dumps(result), code=code)

    def received(self, published, code=0):
        """レビュー本体として、結果を受け取る。"""
        position = (published["review_id"], published["round_number"])
        got = self.script("body_resolve_findings.py", self.root, *position, code=code)
        if code:
            return got["errors"]
        return json.loads(Path(got["path"]).read_text(encoding="utf-8"))

    # --- 5.1 依頼が伝えること ---

    def test_the_request_tells_everything_as_given(self):
        self.write("CLAUDE.md", "x")
        self.write(".doc_structure.yaml", DECLARATION)
        target = "`docs/` の設計書。\n認証まわりだけ\n"
        scope, focus = "ログインまで。\n- 退会は後\n", "権限の確認を、特によく見て\n"
        request = self.request(
            *("--scope-file", self.write(".temp/s.txt", scope)),
            *("--focus-file", self.write(".temp/f.txt", focus)),
            *("--reference-ids", "DLID-0123456789ab", "dl-abc123"),
            target=target,
        )
        del request["submission"], request["find_identifier"]
        self.assertEqual(
            request,
            {
                "look_for": "致命的な問題に加えて、重要な問題も見つけてください。",
                "target": target,
                "project_root": str(self.root),
                "instruction_files": [f"{self.root}/CLAUDE.md"],
                "rules": [f"{self.root}/foo/"],
                "specs": [f"{self.root}/bar/**/design/"],
                "reference_ids": ["DLID-0123456789ab", "dl-abc123"],
                "scope": scope,
                "focus": focus,
            },
        )

    def test_what_was_not_given_is_not_in_the_request(self):
        self.assertEqual(
            set(self.request()),
            {"look_for", "target", "project_root", "find_identifier", "submission"},
        )

    def test_the_request_does_not_grow_with_the_number_of_files(self):
        self.write(".doc_structure.yaml", DECLARATION)
        before = self.publish()
        for number in range(300):
            self.write(f"bar/x/design/{number}.md", "x")
        after = self.publish()
        sizes = [Path(p["request_path"]).stat().st_size for p in (before, after)]
        self.assertEqual(*sizes)

    def test_every_instruction_file_of_the_project_is_told(self):
        self.write("CLAUDE.md", "全体")
        (self.root / "AGENTS.md").symlink_to("CLAUDE.md")
        self.write("docs/CLAUDE.md", "文書")
        self.write("docs/AGENTS.md", "文書（別の AI 向け）")
        self.assertEqual(
            self.request()["instruction_files"],
            [
                f"{self.root}/{name}"
                for name in ("CLAUDE.md", "docs/CLAUDE.md", "docs/AGENTS.md")
            ],
        )

    def test_a_broken_declaration_is_reported(self):
        self.write(".doc_structure.yaml", "rules:\n")
        self.assertIn("doc_structure", self.publish(code=1)["errors"][0])

    def test_the_command_finds_where_an_identifier_is(self):
        self.write("bar/a.md", "# 保存期間<!-- dl-bbbbbb -->\n")
        command = self.request()["find_identifier"].replace("{識別子}", "dl-bbbbbb")
        found = subprocess.run(
            shlex.split(command), capture_output=True, encoding="utf-8", check=True
        ).stdout
        self.assertIn("bar/a.md:1:", found)

    def test_the_signal_tells_where_to_read(self):
        published = self.publish()
        signal = Path(published["signal_path"]).read_text(encoding="utf-8")
        self.assertIn(f"- 頼み方: {GUIDE}\n", signal)
        self.assertIn(f"- 今回の依頼: {published['request_path']}\n", signal)

    def test_an_empty_target_is_not_requested(self):
        self.assertIn("空", self.publish(target=" \n", code=1)["errors"][0])

    # --- 5.2 どの程度の問題を見つけてほしいか ---

    def test_only_what_to_look_for_changes_with_the_level(self):
        requests = [
            self.request("--level", level) for level in ("critical", "major", "minor")
        ]
        self.assertEqual(
            [request.pop("look_for") for request in requests],
            [
                "致命的な問題を見つけてください。",
                "致命的な問題に加えて、重要な問題も見つけてください。",
                "致命的な問題と重要な問題に加えて、軽微な問題も見つけてください。",
            ],
        )
        for request in requests:
            del request["submission"]
        self.assertEqual(requests, [requests[0]] * 3)

    # --- 6.2・6.3 結果を受け取る。所見なしと、受け渡しの失敗を区別する ---

    def test_findings_reach_the_parent_whatever_the_level(self):
        published = self.publish()
        sent = [finding(), finding(level="minor"), without(finding(), "level")]
        self.reply(published, sent, ["実行環境では確かめていない"])
        result = self.received(published)
        self.assertEqual([f.pop("finding_id") for f in result["findings"]], [1, 2, 3])
        self.assertEqual(result["findings"], sent)
        self.assertEqual(result["unverified"], ["実行環境では確かめていない"])

    def test_no_findings_is_a_result_but_no_reply_is_not(self):
        published = self.publish()
        self.assertIn("結果がありません", self.received(published, code=1)[0])
        self.reply(published, [])
        self.assertEqual(self.received(published)["findings"], [])

    def test_an_unreadable_target_is_not_no_findings(self):
        published = self.publish()
        position = (published["review_id"], published["round_number"])
        self.script("reviewer_abort.py", self.root, *position)
        self.assertIn("target_unreadable", self.received(published, code=1)[0])

    def test_the_reviewer_is_told_what_is_missing_and_can_send_again(self):
        published = self.publish()
        for name in ("location", "problem", "scenario", "impact", "evidence", "fix"):
            with self.subTest(name=name):
                sent = [finding(), without(finding(), name)]
                errors = self.reply(published, sent, code=1)["errors"]
                self.assertEqual(len(errors), 1)
                self.assertIn(f"所見 2 に {name}".split(" に ")[0], errors[0])
                self.assertIn(name, errors[0])
                self.received(published, code=1)
        self.reply(published, [finding()])
        self.assertEqual(len(self.received(published)["findings"]), 1)

    # --- 7.4 直した後は、同じレビュアーに見せる ---

    def test_review_again_tells_how_every_earlier_finding_was_handled(self):
        first = self.publish()
        self.reply(first, [finding()] * 4)
        again = ("--review-id", first["review_id"], "--round-number", 2)
        self.assertEqual(
            self.script("advance_round.py", self.root, first["review_id"], 1),
            {"round_number": 2},
        )
        rejected = [{"finding_id": 2, "reason": "40 行が正しい"}]
        questions = [{"finding_id": 4, "reason": "12 行には無い"}]
        files = (
            *("--rejected-file", self.write(".temp/r.json", json.dumps(rejected))),
            *("--questions-file", self.write(".temp/q.json", json.dumps(questions))),
        )
        self.publish(*again, "--fixed", 1, *files, code=1)
        second = self.publish(*again, "--fixed", 1, "--left", 3, *files)
        request = json.loads(Path(second["request_path"]).read_text(encoding="utf-8"))
        previous = request["previous"]
        told = json.loads(Path(previous.pop("findings")).read_text(encoding="utf-8"))
        self.assertEqual([f["finding_id"] for f in told["findings"]], [1, 2, 3, 4])
        self.assertEqual(previous, {"fixed": [1], "left": [3], "rejected": rejected})
        self.assertEqual(request["questions"], questions)
        # 対象は、最初の依頼と同じである
        self.assertEqual(request["target"], "設計書")
        # 前の回の結果は変わらず、番号は続きになる
        self.reply(second, [finding()])
        self.assertEqual(self.received(second)["findings"][0]["finding_id"], 5)
        self.assertEqual(len(self.received(first)["findings"]), 4)

    def test_everything_is_deleted_at_the_end(self):
        published = self.publish()
        self.script("delete_review.py", self.root, published["review_id"])
        self.assertFalse(Path(published["request_path"]).parent.parent.exists())


if __name__ == "__main__":
    unittest.main()
