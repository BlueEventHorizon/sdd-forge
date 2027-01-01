"""resident_reviewer.py（常駐レビュアーの会話の維持）の単体テスト。

claude と codex は、一時ディレクトリに置いた偽のコマンドに差し替える。PATH にはその
ディレクトリだけを入れ、実物を呼べないようにする。偽のコマンドの出力の形は、実機で観測した
claude 2.1.358 と codex 0.180.0 の出力に合わせている。
"""

import ast
import importlib.util
import io
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from tests import REPO_ROOT

MODULE = REPO_ROOT / "plugins" / "forge" / "scripts" / "review" / "resident_reviewer.py"

_spec = importlib.util.spec_from_file_location("resident_reviewer", MODULE)
resident = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(resident)

# 偽のコマンドの状態は、同じディレクトリの <名前>.json に置く。
# claude の statuses は、会話ごとの status の列で、agents を呼ぶたびに 1 つ進み、最後の値に
# とどまる。null は、会話が一覧から消えることを表す。
FAKE_CLAUDE = """
import json, os, sys
from pathlib import Path
here = Path(__file__).resolve().parent
args = sys.argv[1:]
with open(here / "claude.calls", "a", encoding="utf-8") as fh:
    fh.write(json.dumps({"args": args, "cwd": os.getcwd(), "stdin": sys.stdin.read()}) + "\\n")
path = here / "claude.json"
state = json.loads(path.read_text(encoding="utf-8"))
sessions, statuses = state["sessions"], state["statuses"]
code = 0
if args == ["agents", "--json"]:
    if "raw" in state:
        print(state["raw"])
        sys.exit(state.get("agents_code", 0))
    for session in list(sessions):
        queue = statuses.get(session.get("id"))
        if not queue:
            continue
        status = queue.pop(0) if len(queue) > 1 else queue[0]
        if status is None:
            sessions.remove(session)
            continue
        session["status"] = status
        session["state"] = {"idle": "done", "waiting": "blocked"}.get(status, "working")
        session.pop("waitingFor", None)
        if status == "waiting":
            session["waitingFor"] = "input needed"
    print(json.dumps(sessions))
elif args[:1] == ["--bg"]:
    if state.get("launch_code"):
        print("launch failed", file=sys.stderr)
        code = state["launch_code"]
    else:
        name = args[args.index("--name") + 1]
        print("backgrounded \\u00b7 new00001 \\u00b7 " + name)
        if not state.get("launch_hidden"):
            sessions.append({"pid": 1, "id": "new00001", "cwd": os.getcwd(),
                "kind": "background", "startedAt": 1, "sessionId": "s", "name": name,
                "status": "busy", "state": "working"})
            statuses["new00001"] = state.get("launch_statuses", ["busy", "busy", "idle"])
elif args[:1] == ["stop"] and len(args) == 2:
    if state.get("stop_code"):
        print("No session matching '" + args[1] + "'", file=sys.stderr)
        code = state["stop_code"]
    else:
        print("stopped " + args[1])
    statuses[args[1]] = state.get("stop_statuses", [None])
else:
    print("unexpected arguments", file=sys.stderr)
    code = 99
path.write_text(json.dumps(state), encoding="utf-8")
sys.exit(code)
"""

FAKE_CODEX = """
import json, os, signal, subprocess, sys, time
from pathlib import Path
here = Path(__file__).resolve().parent
args = sys.argv[1:]
with open(here / "codex.calls", "a", encoding="utf-8") as fh:
    fh.write(json.dumps({"args": args, "cwd": os.getcwd(), "stdin": sys.stdin.read()}) + "\\n")
path = here / "codex.json"
state = json.loads(path.read_text(encoding="utf-8"))
print("not json", file=sys.stderr)
if state.get("hang"):
    if state.get("ignore_term"):
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
    pids = here / "codex.pids.tmp"
    pids.write_text(json.dumps([os.getpid(), child.pid]), encoding="utf-8")
    pids.rename(here / "codex.pids")
    time.sleep(120)
if state.get("code"):
    print("codex broke", file=sys.stderr)
    sys.exit(state["code"])
if not state.get("no_thread"):
    print(json.dumps({"type": "thread.started", "thread_id": "th-1"}))
print(json.dumps({"type": "turn.started"}))
if "-o" in args:
    replies = state.get("replies") or ['{"findings": [], "unverified": []}']
    Path(args[args.index("-o") + 1]).write_text(replies[0], encoding="utf-8")
    state["replies"] = replies[1:]
    path.write_text(json.dumps(state), encoding="utf-8")
print(json.dumps({"type": "item.completed", "item": {"type": "agent_message"}}))
print(json.dumps({"type": "turn.completed", "usage": {}}))
"""

REQUEST = ("--review-id", "r1", "--round-number", "1")


class ResidentCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name).resolve()
        self.root = base / "sample"
        self.root.mkdir()
        self.bin = base / "bin"
        self.bin.mkdir()
        self.record_file = self.root / ".temp/forge/review/resident_claude.json"
        self.codex_record_file = self.record_file.with_name("resident_codex.json")

        patcher = mock.patch.dict(os.environ, {"PATH": str(self.bin)})
        patcher.start()
        self.addCleanup(patcher.stop)

        # 進むのは sleep したときだけの時計
        self.now = 0

        def advance(seconds):
            self.now += seconds

        for name, fake in (("clock", lambda: self.now), ("sleep", advance)):
            patcher = mock.patch.object(resident, name, fake)
            patcher.start()
            self.addCleanup(patcher.stop)

    def install(self, name, body, state):
        path = self.bin / name
        path.write_text(f"#!{sys.executable}\n{body}", encoding="utf-8")
        path.chmod(0o755)
        (self.bin / f"{name}.json").write_text(json.dumps(state), encoding="utf-8")

    def install_claude(self, sessions=(), statuses=None, **state):
        self.install(
            "claude",
            FAKE_CLAUDE,
            {"sessions": list(sessions), "statuses": statuses or {}, **state},
        )

    def install_codex(self, **state):
        self.install("codex", FAKE_CODEX, state)

    def session(self, **changes):
        return {
            "pid": 10,
            "id": "aaaa1111",
            "cwd": str(self.root),
            "kind": "background",
            "startedAt": 1,
            "sessionId": "s-1",
            "name": "forge-reviewer-sample",
            "status": "idle",
            "state": "done",
            **changes,
        }

    def write_record(self, path=None, **changes):
        path = path or self.record_file
        record = {
            "conversation_id": "aaaa1111",
            "unknown": "keep",
            **changes,
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(record), encoding="utf-8")
        return record

    def read_record(self, path=None):
        return json.loads((path or self.record_file).read_text(encoding="utf-8"))

    def run_cli(self, command, backend, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            code = resident.main(
                [
                    command,
                    "--backend",
                    backend,
                    "--project-root",
                    str(self.root),
                    *args,
                ]
            )
        payload = json.loads(out.getvalue())
        if code != 0:
            self.assertTrue(payload["errors"])
            self.assertIsInstance(payload["errors"], list)
        return code, payload

    def ensure_claude(self):
        return self.run_cli("ensure", "claude", "--model", "model-x")

    def calls(self, name="claude"):
        path = self.bin / f"{name}.calls"
        if not path.exists():
            return []
        return [
            json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
        ]

    def calls_of(self, first):
        return [call for call in self.calls() if call["args"][0] == first]

    def assert_conversation_cleared(self, record):
        self.assertNotIn("conversation_id", record)
        self.assertEqual(record["unknown"], "keep")


class EnsureClaudeTest(ResidentCase):
    def test_continues_the_recorded_conversation(self):
        self.install_claude([self.session(), self.session(id="bbbb2222")])
        before = self.write_record()
        code, payload = self.ensure_claude()
        self.assertEqual(code, 0)
        self.assertEqual(
            payload,
            {
                "backend": "claude",
                "name": "forge-reviewer-sample",
                "conversation_id": "aaaa1111",
                "continued": True,
            },
        )
        self.assertEqual(self.calls_of("--bg"), [])
        self.assertEqual(self.read_record(), before)

    def test_does_not_launch_twice_when_the_record_is_gone_or_broken(self):
        for text in (None, "{broken", "[]"):
            with self.subTest(record=text):
                self.install_claude([self.session()])
                if text is not None:
                    self.record_file.write_text(text, encoding="utf-8")
                code, payload = self.ensure_claude()
                self.assertEqual(code, 0)
                self.assertTrue(payload["continued"])
                self.assertEqual(self.calls_of("--bg"), [])
                self.assertEqual(
                    self.read_record(),
                    {"conversation_id": "aaaa1111"},
                )

    def test_found_conversation_does_not_inherit_the_state_of_another(self):
        self.install_claude([self.session()])
        self.write_record(conversation_id="old00000")
        self.assertEqual(self.ensure_claude()[0], 0)
        record = self.read_record()
        self.assertEqual(record.pop("conversation_id"), "aaaa1111")
        self.assert_conversation_cleared(record)

    def test_launches_with_the_designed_arguments_and_the_given_model(self):
        self.install_claude()
        self.write_record(conversation_id="gone0000")
        code, payload = self.ensure_claude()
        self.assertEqual(code, 0)
        self.assertEqual(payload["conversation_id"], "new00001")
        self.assertFalse(payload["continued"])
        (call,) = self.calls_of("--bg")
        self.assertEqual(
            call["args"][:-1],
            [
                "--bg",
                "--name",
                "forge-reviewer-sample",
                "--model",
                "model-x",
                "--permission-mode",
                "auto",
                "--disallowedTools",
                "Write,Edit,NotebookEdit",
                "--",
            ],
        )
        self.assertEqual(call["cwd"], str(self.root))
        message = call["args"][-1]
        self.assertNotIn("文書検索のスキル", message)
        record = self.read_record()
        self.assertEqual(record.pop("conversation_id"), "new00001")
        self.assert_conversation_cleared(record)

    def test_does_not_use_sessions_that_are_not_its_own(self):
        others = (
            self.session(cwd=str(self.root.parent)),
            self.session(name="another"),
            self.session(kind="interactive"),
        )
        for other in others:
            with self.subTest(other=other):
                self.record_file.unlink(missing_ok=True)
                self.install_claude([other])
                self.write_record()
                code, payload = self.ensure_claude()
                self.assertEqual(code, 0)
                self.assertEqual(payload["conversation_id"], "new00001")

    def test_ignores_interactive_sessions_without_id(self):
        interactive = self.session(kind="interactive")
        del interactive["id"], interactive["state"]
        self.install_claude([interactive])
        self.assertEqual(self.ensure_claude()[1]["conversation_id"], "new00001")

    def test_cwd_is_compared_by_real_path(self):
        link = self.root.parent / "link"
        link.symlink_to(self.root)
        self.install_claude([self.session(cwd=str(link))])
        self.assertTrue(self.ensure_claude()[1]["continued"])

    def test_picks_the_added_conversation_when_two_already_exist(self):
        self.install_claude([self.session(), self.session(id="bbbb2222")])
        code, payload = self.ensure_claude()
        self.assertEqual(code, 0)
        self.assertEqual(payload["conversation_id"], "new00001")

    def test_missing_command_is_reported(self):
        code, payload = self.ensure_claude()
        self.assertEqual(code, 1)
        self.assertIn("導入", payload["errors"][0])

    def test_launch_failure_is_reported_and_not_recorded(self):
        self.install_claude(launch_code=2)
        code, payload = self.ensure_claude()
        self.assertEqual(code, 1)
        self.assertIn("launch failed", payload["errors"][0])
        self.assertFalse(self.record_file.exists())

    def test_launched_conversation_that_never_appears_is_an_error(self):
        self.install_claude(launch_hidden=True)
        code, _ = self.ensure_claude()
        self.assertEqual(code, 1)
        self.assertEqual(self.now, 30)

    def test_waiting_or_ending_during_launch_is_an_error_but_is_recorded(self):
        for last, word in (
            ("waiting", "claude attach new00001"),
            (None, "終わりました"),
        ):
            with self.subTest(last=last):
                self.record_file.unlink(missing_ok=True)
                self.install_claude(launch_statuses=["busy", "busy", last])
                code, payload = self.ensure_claude()
                self.assertEqual(code, 1)
                self.assertIn(word, payload["errors"][0])
                self.assertEqual(self.read_record()["conversation_id"], "new00001")

    def test_unknown_output_is_not_interpreted(self):
        for raw, agents_code in (
            ('{"sessions": []}', 0),
            ("[1]", 0),
            ("text", 0),
            ("[]", 1),
        ):
            with self.subTest(raw=raw, code=agents_code):
                self.install_claude(raw=raw, agents_code=agents_code)
                self.assertEqual(self.ensure_claude()[0], 1)
                self.assertEqual(self.calls_of("--bg"), [])


class WaitTest(ResidentCase):
    def wait(self, statuses, *args):
        self.install_claude([self.session()], {"aaaa1111": statuses})
        self.write_record()
        return self.run_cli("wait", "claude", *args)

    def test_ends_when_idle_after_busy(self):
        code, payload = self.wait(["idle", "busy", "busy", "idle"])
        self.assertEqual((code, payload["observed_busy"]), (0, True))
        self.assertEqual(self.now, 3)

    def test_ends_after_30_seconds_without_busy(self):
        code, payload = self.wait(["idle"])
        self.assertEqual((code, payload["observed_busy"]), (0, False))
        self.assertEqual(self.now, 30)

    def test_busy_has_no_time_limit(self):
        code, payload = self.wait(["busy"] * 40 + ["idle"])
        self.assertEqual((code, payload["observed_busy"]), (0, True))
        self.assertEqual(self.now, 40)

    def test_waiting_returns_4(self):
        code, payload = self.wait(["busy", "waiting"])
        self.assertEqual(code, 4)
        self.assertEqual(payload["waitingFor"], "input needed")
        self.assertEqual(payload["conversation_id"], "aaaa1111")

    def test_ended_session_returns_3(self):
        self.assertEqual(self.wait(["busy", None])[0], 3)

    def test_without_a_recorded_conversation_returns_3(self):
        self.install_claude()
        self.assertEqual(self.run_cli("wait", "claude")[0], 3)

    def test_unknown_status_is_an_error(self):
        code, payload = self.wait(["busy", "paused"])
        self.assertEqual(code, 1)
        self.assertIn("paused", payload["errors"][0])

    def test_after_approval_outlasts_a_long_approval(self):
        code, payload = self.wait(
            ["waiting"] * 40 + ["busy", "idle"], "--after-approval"
        )
        self.assertEqual((code, payload["observed_busy"]), (0, True))
        self.assertEqual(self.now, 41)

    def test_after_approval_counts_30_seconds_from_the_end_of_the_approval(self):
        code, payload = self.wait(["waiting"] * 35 + ["idle"], "--after-approval")
        self.assertEqual((code, payload["observed_busy"]), (0, False))
        self.assertEqual(self.now, 35 + 30)

    def test_after_approval_returns_4_only_for_a_new_approval(self):
        code, _ = self.wait(
            ["waiting", "waiting", "busy", "waiting"], "--after-approval"
        )
        self.assertEqual(code, 4)
        self.assertEqual(self.now, 3)

    def test_after_approval_when_the_approval_is_already_over(self):
        code, payload = self.wait(["idle"], "--after-approval")
        self.assertEqual((code, payload["observed_busy"]), (0, False))
        self.assertEqual(self.now, 30)

    def test_after_approval_reports_a_session_that_ended(self):
        self.assertEqual(self.wait(["waiting", None], "--after-approval")[0], 3)


class FinishClaudeTest(ResidentCase):
    def test_stops_its_own_session(self):
        self.install_claude(
            [self.session(), self.session(id="bbbb2222")], stop_statuses=["busy", None]
        )
        self.write_record()
        code, payload = self.run_cli("finish", "claude")
        self.assertEqual((code, payload["stopped"]), (0, True))
        self.assertEqual(
            [call["args"] for call in self.calls_of("stop")], [["stop", "aaaa1111"]]
        )
        self.assert_conversation_cleared(self.read_record())
        self.assertEqual(self.now, 1)

    def test_never_stops_a_session_that_differs_in_one_point(self):
        for change in (
            {"id": "bbbb2222"},
            {"name": "forge-reviewer-other"},
            {"cwd": str(self.root.parent)},
            {"kind": "interactive"},
        ):
            with self.subTest(change=change):
                self.install_claude([self.session(**change)])
                self.write_record()
                code, payload = self.run_cli("finish", "claude")
                self.assertEqual((code, payload["stopped"]), (0, False))
                self.assertEqual(self.calls_of("stop"), [])
                self.assert_conversation_cleared(self.read_record())

    def test_does_nothing_without_a_record_or_a_command(self):
        for backend in ("claude", "codex"):
            self.assertEqual(self.run_cli("finish", backend)[0], 0)
        self.assertFalse((self.root / ".temp").exists())

    def test_session_that_does_not_disappear_is_an_error_and_keeps_the_record(self):
        self.install_claude([self.session()], stop_code=1, stop_statuses=["idle"])
        before = self.write_record()
        code, payload = self.run_cli("finish", "claude")
        self.assertEqual(code, 1)
        self.assertIn("claude stop aaaa1111", payload["errors"][0])
        self.assertEqual(self.now, 30)
        self.assertEqual(self.read_record(), before)

    def test_failed_stop_is_a_success_when_the_session_is_gone(self):
        self.install_claude([self.session()], stop_code=1)
        self.write_record()
        self.assertEqual(self.run_cli("finish", "claude")[0], 0)
        self.assert_conversation_cleared(self.read_record())


class CodexTest(ResidentCase):
    RESULT = {
        "findings": [
            {
                "location": ["/p/a.md:1"],
                "problem": "p",
                "scenario": "s",
                "impact": "i",
                "evidence": "e",
                "fix": "f",
            }
        ],
        "unverified": [],
    }

    def setUp(self):
        super().setUp()
        self.round = self.root / ".temp/forge/review/r1/1"
        self.round.mkdir(parents=True)
        (self.round / "signal.txt").write_text("合図\n2 行目", encoding="utf-8")

    def signal(self, *replies, **state):
        self.install_codex(
            replies=[r if isinstance(r, str) else json.dumps(r) for r in replies],
            **state,
        )
        self.write_record(self.codex_record_file, conversation_id="th-1")
        return self.run_cli("signal", "codex", *REQUEST)

    def result(self):
        path = self.round / "review_result.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None

    def test_launches_read_only(self):
        self.install_codex()
        code, payload = self.run_cli("ensure", "codex")
        self.assertEqual(code, 0)
        self.assertEqual(payload["conversation_id"], "th-1")
        self.assertFalse(payload["continued"])
        (call,) = self.calls("codex")
        self.assertEqual(
            call["args"][:-1],
            ["exec", "--json", "--sandbox", "read-only", "-C", str(self.root)],
        )
        self.assertEqual(call["stdin"], "")
        self.assertIn("文書検索のスキルを使わず", call["args"][-1])
        self.assertEqual(
            self.read_record(self.codex_record_file), {"conversation_id": "th-1"}
        )
        self.assertTrue(self.run_cli("ensure", "codex")[1]["continued"])
        self.assertEqual(len(self.calls("codex")), 1)

    def test_failed_launch_is_not_recorded(self):
        for state, word in (
            ({"code": 1}, "codex broke"),
            ({"no_thread": 1}, "thread_id"),
        ):
            with self.subTest(state=state):
                self.install_codex(**state)
                code, payload = self.run_cli("ensure", "codex")
                self.assertEqual(code, 1)
                self.assertIn(word, payload["errors"][0])
                self.assertFalse(self.codex_record_file.exists())

    def test_missing_command_is_reported(self):
        self.write_record(self.codex_record_file)
        self.assertEqual(self.run_cli("ensure", "codex")[0], 1)
        self.assertEqual(self.run_cli("signal", "codex", *REQUEST)[0], 1)

    def test_the_last_reply_becomes_the_result(self):
        for reply in (
            self.RESULT,
            "```json\n" + json.dumps(self.RESULT, indent=2) + "\n```\n",
        ):
            with self.subTest(reply=reply):
                (self.round / "review_result.json").unlink(missing_ok=True)
                (self.bin / "codex.calls").unlink(missing_ok=True)
                self.assertEqual(self.signal(reply)[0], 0)
                (found,) = self.result()["findings"]
                self.assertEqual(found, {**self.RESULT["findings"][0], "finding_id": 1})
                (call,) = self.calls("codex")
                self.assertEqual(
                    call["args"],
                    [
                        *("exec", "resume", "--json", "-o"),
                        str(self.round / "reply.txt"),
                        *("-c", 'sandbox_mode="read-only"', "th-1"),
                        "合図\n2 行目",
                    ],
                )

    def test_an_incomplete_reply_is_asked_for_once_more(self):
        code, _ = self.signal("所見はありません", self.RESULT)
        self.assertEqual(code, 0)
        self.assertEqual(len(self.result()["findings"]), 1)
        again = self.calls("codex")[1]["args"][-1]
        self.assertIn("JSON として読めません", again)
        self.assertIn("レビューはやり直さず", again)

    def test_replies_that_stay_incomplete_are_not_no_findings(self):
        code, payload = self.signal("x", {"findings": []})
        self.assertEqual(code, 5)
        self.assertIn("unverified", payload["errors"][0])
        self.assertIsNone(self.result())
        self.assertEqual(len(self.calls("codex")), 2)

    def test_an_unreadable_target_is_recorded(self):
        self.assertEqual(self.signal({"exit": "target_unreadable"})[0], 0)
        self.assertEqual(self.result()["exit"], "target_unreadable")

    def test_signal_returns_3_when_the_conversation_cannot_continue(self):
        code, payload = self.signal(code=1)
        self.assertEqual(code, 3)
        self.assertIn("codex broke", payload["errors"][0])
        self.codex_record_file.unlink()
        self.assertEqual(self.run_cli("signal", "codex", *REQUEST)[0], 3)

    def test_finish_only_clears_the_record(self):
        self.write_record(self.codex_record_file)
        self.assertEqual(self.run_cli("finish", "codex")[0], 0)
        self.assert_conversation_cleared(self.read_record(self.codex_record_file))


class StopCodexTest(ResidentCase):
    """script を実際のプロセスとして動かし、止めたときに Codex も終わることを確かめる。"""

    def alive(self, pid):
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        return True

    def wait_for(self, condition):
        deadline = time.monotonic() + 20
        while not condition():
            self.assertLess(time.monotonic(), deadline, "時間内に成り立たない")
            time.sleep(0.05)

    def stop_running(self, signum, *command, **state):
        self.install_codex(hang=True, **state)
        pids_file = self.bin / "codex.pids"
        pids_file.unlink(missing_ok=True)
        code = (
            "import sys; sys.path.insert(0, sys.argv.pop(1)); import resident_reviewer as r;"
            "r.STOP_GRACE_SECONDS = 1; sys.exit(r.main())"
        )
        proc = subprocess.Popen(
            [sys.executable, "-c", code, str(MODULE.parent), *command]
            + ["--backend", "codex", "--project-root", str(self.root)],
            stdout=subprocess.PIPE,
            text=True,
        )
        try:
            self.wait_for(pids_file.exists)
            pids = json.loads(pids_file.read_text(encoding="utf-8"))
            proc.send_signal(signum)
            out, _ = proc.communicate(timeout=20)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.communicate()
        self.assertEqual(proc.returncode, 1)
        self.assertIn(signal.Signals(signum).name, json.loads(out)["errors"][0])
        for pid in pids:
            self.wait_for(lambda pid=pid: not self.alive(pid))

    def test_stopping_signal_ends_codex_and_its_children(self):
        self.write_record(self.codex_record_file)
        signal_file = self.root / ".temp/forge/review/r1/1/signal.txt"
        signal_file.parent.mkdir(parents=True)
        signal_file.write_text("合図", encoding="utf-8")
        for signum in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            with self.subTest(signum=signum):
                self.stop_running(signum, "signal", *REQUEST)

    def test_codex_that_ignores_sigterm_is_killed(self):
        self.write_record(self.codex_record_file)
        signal_file = self.root / ".temp/forge/review/r1/1/signal.txt"
        signal_file.parent.mkdir(parents=True)
        signal_file.write_text("合図", encoding="utf-8")
        self.stop_running(signal.SIGTERM, "signal", *REQUEST, ignore_term=True)

    def test_stopping_ensure_ends_codex_and_records_nothing(self):
        self.stop_running(signal.SIGTERM, "ensure")
        self.assertFalse(self.codex_record_file.exists())


class ArgumentsTest(ResidentCase):
    def test_invalid_arguments_exit_with_2(self):
        root = ["--project-root", str(self.root)]
        for argv in (
            ["ensure", "--backend", "claude", *root],
            ["wait", "--backend", "codex", *root],
            ["signal", "--backend", "claude", *REQUEST, *root],
            ["signal", "--backend", "codex", *root],
            ["finish", "--backend", "agent-review", *root],
        ):
            with self.subTest(argv=argv), redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as caught:
                    resident.main(argv)
                self.assertEqual(caught.exception.code, 2)

    def test_project_root_must_exist(self):
        self.root = self.root / "missing"
        self.assertEqual(self.run_cli("finish", "claude")[0], 1)


class SourceTest(unittest.TestCase):
    def test_imports_only_the_standard_library_and_the_common_script(self):
        modules = set()
        for node in ast.walk(ast.parse(MODULE.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                modules.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                self.assertEqual(node.level, 0)
                modules.add(node.module.split(".")[0])
        self.assertEqual(
            modules - set(sys.stdlib_module_names),
            {"review_common", "reviewer_abort", "reviewer_finish"},
        )


if __name__ == "__main__":
    unittest.main()
