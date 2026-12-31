"""resident_reviewer.py（常駐レビュアーの会話の維持）の単体テスト。

claude と codex は、一時ディレクトリに置いた偽のコマンドに差し替える。PATH にはその
ディレクトリだけを入れ、実物を呼べないようにする。偽のコマンドの出力の形は、実機で観測した
claude 2.1.358 と codex 0.180.0 の出力に合わせている。変わったファイルを求めるテストだけは、
実物の git も PATH に加え、一時ディレクトリに作ったリポジトリで確かめる。
"""

import ast
import importlib.util
import io
import json
import os
import shutil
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
state = json.loads((here / "codex.json").read_text(encoding="utf-8"))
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
print(json.dumps({"type": "item.completed", "item": {"type": "agent_message"}}))
print(json.dumps({"type": "turn.completed", "usage": {}}))
"""

REAL_GIT = shutil.which("git")

STATE_KEYS = ("last_request", "snapshot", "pending")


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
            "reviewer_name": "sample@claude:reviewer",
            "reviewer_address": "addr-1",
            "thread": 5,
            "last_request": 16,
            "snapshot": {"head": "h", "files": {}},
            "pending": {"head": "p", "files": {}},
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
        for key in ("conversation_id", *STATE_KEYS):
            self.assertNotIn(key, record)
        self.assertEqual(record["reviewer_name"], "sample@claude:reviewer")
        self.assertEqual(record["reviewer_address"], "addr-1")
        self.assertEqual(record["thread"], 5)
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
                "reviewer_name": "sample@claude:reviewer",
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
                    {
                        "conversation_id": "aaaa1111",
                        "reviewer_name": "sample@claude:reviewer",
                    },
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
        for word in (
            "sample@claude:reviewer",
            "addr-1",
            "whoami",
            "resume_agent",
            "register_agent",
            "unique: true",
            "forge の review スキル",
        ):
            self.assertIn(word, message)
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
    def test_stops_its_own_session_and_keeps_name_and_thread(self):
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
    APPROVAL = 'mcp_servers.crosstalk.default_tools_approval_mode="approve"'

    def setUp(self):
        super().setUp()
        self.message_file = self.root / "signal.md"
        self.message_file.write_text("合図\n2 行目", encoding="utf-8")

    def signal(self):
        return self.run_cli("signal", "codex", "--message-file", str(self.message_file))

    def test_launches_read_only_with_crosstalk_approved(self):
        self.install_codex()
        code, payload = self.run_cli("ensure", "codex")
        self.assertEqual(code, 0)
        self.assertEqual(payload["conversation_id"], "th-1")
        self.assertFalse(payload["continued"])
        self.assertEqual(payload["reviewer_name"], "sample@codex:reviewer")
        (call,) = self.calls("codex")
        self.assertEqual(
            call["args"][:-1],
            [
                "exec",
                "--json",
                "--sandbox",
                "read-only",
                "-c",
                self.APPROVAL,
                "-C",
                str(self.root),
            ],
        )
        self.assertEqual(call["stdin"], "")
        self.assertIn("文書検索のスキルを使わず", call["args"][-1])
        self.assertEqual(
            self.read_record(self.codex_record_file),
            {"conversation_id": "th-1", "reviewer_name": "sample@codex:reviewer"},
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
        self.assertEqual(self.signal()[0], 1)

    def test_signal_resumes_read_only_with_crosstalk_approved(self):
        self.install_codex()
        self.write_record(self.codex_record_file, conversation_id="th-1")
        self.assertEqual(self.signal()[0], 0)
        (call,) = self.calls("codex")
        self.assertEqual(
            call["args"],
            [
                "exec",
                "resume",
                "--json",
                "-c",
                self.APPROVAL,
                "-c",
                'sandbox_mode="read-only"',
                "th-1",
                "合図\n2 行目",
            ],
        )
        self.assertEqual((call["cwd"], call["stdin"]), (str(self.root), ""))
        self.assertTrue(self.message_file.exists())

    def test_signal_returns_3_when_the_conversation_cannot_continue(self):
        self.install_codex(code=1)
        self.assertEqual(self.signal()[0], 3)
        self.assertEqual(self.calls("codex"), [])
        self.write_record(self.codex_record_file)
        code, payload = self.signal()
        self.assertEqual(code, 3)
        self.assertIn("codex broke", payload["errors"][0])

    def test_signal_with_an_unreadable_message_file_is_an_error(self):
        self.install_codex()
        self.write_record(self.codex_record_file)
        self.message_file.unlink()
        self.assertEqual(self.signal()[0], 1)

    def test_finish_only_clears_the_record(self):
        self.write_record(
            self.codex_record_file, reviewer_name="sample@claude:reviewer"
        )
        self.assertEqual(self.run_cli("finish", "codex")[0], 0)
        self.assert_conversation_cleared(self.read_record(self.codex_record_file))


class StartupMessageTest(ResidentCase):
    def test_tells_the_reviewer_to_end_its_turn_instead_of_polling(self):
        """受信を待つ操作を呼び続けると、起動のコマンドが終わらない（Codex の実機で起きた）。"""
        for backend in resident.BACKENDS:
            with self.subTest(backend=backend):
                message = resident.startup_message(self.root, backend, {})
                self.assertIn("応答を終えてください", message)
                self.assertIn("wait_for_inbox などの受信を待つ操作を呼ばない", message)
                self.assertNotIn("待ってください", message)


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
        message = self.root / "signal.md"
        message.write_text("合図", encoding="utf-8")
        for signum in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            with self.subTest(signum=signum):
                self.stop_running(signum, "signal", "--message-file", str(message))

    def test_codex_that_ignores_sigterm_is_killed(self):
        self.write_record(self.codex_record_file)
        message = self.root / "signal.md"
        message.write_text("合図", encoding="utf-8")
        self.stop_running(
            signal.SIGTERM, "signal", "--message-file", str(message), ignore_term=True
        )

    def test_stopping_ensure_ends_codex_and_records_nothing(self):
        self.stop_running(signal.SIGTERM, "ensure")
        self.assertFalse(self.codex_record_file.exists())


class NoteAndArgumentsTest(ResidentCase):
    def test_note_updates_only_the_given_values(self):
        before = self.write_record()
        self.assertEqual(self.run_cli("note", "claude", "--address", "addr-2")[0], 0)
        self.assertEqual(self.read_record(), {**before, "reviewer_address": "addr-2"})
        self.assertEqual(self.run_cli("note", "claude", "--thread", "9")[0], 0)
        self.assertEqual(
            self.read_record(), {**before, "reviewer_address": "addr-2", "thread": 9}
        )

    def test_invalid_arguments_exit_with_2(self):
        root = ["--project-root", str(self.root)]
        for argv in (
            ["note", "--backend", "claude", *root],
            ["ensure", "--backend", "claude", *root],
            ["wait", "--backend", "codex", *root],
            ["signal", "--backend", "claude", "--message-file", "x", *root],
            ["finish", "--backend", "agent-review", *root],
        ):
            with self.subTest(argv=argv), redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as caught:
                    resident.main(argv)
                self.assertEqual(caught.exception.code, 2)

    def test_project_root_must_exist(self):
        self.root = self.root / "missing"
        self.assertEqual(self.run_cli("finish", "claude")[0], 1)


class ChangesTest(ResidentCase):
    UNKNOWN = {"known": False}

    def setUp(self):
        super().setUp()
        git = self.bin / "git"
        git.write_text(f'#!/bin/sh\nexec "{REAL_GIT}" "$@"\n', encoding="utf-8")
        git.chmod(0o755)
        # 利用者の git の設定に左右されないようにする
        patcher = mock.patch.dict(
            os.environ,
            {
                "GIT_CONFIG_GLOBAL": os.devnull,
                "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_AUTHOR_NAME": "Test User",
                "GIT_AUTHOR_EMAIL": "test@example.com",
                "GIT_COMMITTER_NAME": "Test User",
                "GIT_COMMITTER_EMAIL": "test@example.com",
            },
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        self.init(self.root)
        for name in ("a.md", "b.md", "docs/c.md"):
            self.write(name, f"{name}\n")
        self.commit()

    def git(self, *args, cwd=None):
        return subprocess.run(
            ["git", *args], cwd=cwd or self.root, capture_output=True, check=True
        ).stdout

    def git_id(self, *args):
        return self.git(*args).decode("ascii").strip()

    def init(self, path):
        path.mkdir(exist_ok=True)
        self.git("init", "-b", "main", cwd=path)

    def commit(self, cwd=None):
        self.git("add", "-A", cwd=cwd)
        self.git("commit", "--allow-empty", "-m", "c", cwd=cwd)

    def write(self, name, text="new\n"):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def changes(self, backend="claude"):
        with redirect_stderr(io.StringIO()):
            code, payload = self.run_cli("changes", backend)
        self.assertEqual(code, 0)
        return payload

    def note(self, number=1):
        self.assertEqual(self.run_cli("note", "claude", "--request", str(number))[0], 0)

    def send(self):
        """差を求めて、依頼を送れたことにする。"""
        self.changes()
        self.note()

    def assert_changes(self, changed=(), deleted=()):
        self.assertEqual(
            self.changes(),
            {"known": True, "changed": sorted(changed), "deleted": sorted(deleted)},
        )

    def test_first_request_is_unknown_and_the_state_is_kept_as_pending(self):
        self.write("a.md")
        self.assertEqual(self.changes(), self.UNKNOWN)
        self.assertEqual(
            self.read_record(),
            {
                "pending": {
                    "head": self.git_id("rev-parse", "HEAD"),
                    "files": {"a.md": self.git_id("hash-object", "a.md")},
                }
            },
        )

    def test_nothing_changed(self):
        self.send()
        self.assert_changes()

    def test_codex_uses_its_own_record(self):
        self.assertEqual(self.changes("codex"), self.UNKNOWN)
        self.assertEqual(self.run_cli("note", "codex", "--request", "3")[0], 0)
        self.write("a.md")
        self.assertEqual(self.changes("codex")["changed"], ["a.md"])
        self.assertFalse(self.record_file.exists())

    def test_changes_across_commits(self):
        self.write("a.md", "first\n")
        self.send()
        self.commit()
        # commit しただけで、中身は変わらない
        self.assert_changes()
        self.write("a.md", "second\n")
        self.write("b.md", "second\n")
        self.commit()
        self.assert_changes(["a.md", "b.md"])
        self.write("a.md", "first\n")
        self.assert_changes(["b.md"])

    def test_untracked_staged_and_deleted_files(self):
        self.send()
        self.write("new/untracked.md")
        self.write("staged.md")
        self.write("b.md")
        self.git("add", "staged.md", "b.md")
        (self.root / "a.md").unlink()
        self.git("rm", "docs/c.md")
        expected = (
            ["new/untracked.md", "staged.md", "b.md"],
            ["a.md", "docs/c.md"],
        )
        self.assert_changes(*expected)
        self.commit()
        self.assert_changes(*expected)
        self.send()
        self.assert_changes()

    def test_deleted_file_is_reported_again_only_when_it_returns(self):
        (self.root / "a.md").unlink()
        self.send()
        self.assert_changes()
        self.write("a.md", "a.md\n")
        self.assert_changes(["a.md"])

    def test_untracked_file_that_disappears_is_deleted(self):
        self.write("draft.md")
        self.send()
        (self.root / "draft.md").unlink()
        self.assert_changes(deleted=["draft.md"])

    def test_staged_file_that_is_gone_is_not_a_change(self):
        self.send()
        self.write("draft.md")
        self.git("add", "draft.md")
        (self.root / "draft.md").unlink()
        self.assert_changes()

    def test_reverted_changes_are_not_listed(self):
        self.send()
        self.write("a.md")
        self.write("a.md", "a.md\n")
        self.assert_changes()
        # 控えた時点で変わっていたものを commit の内容に戻せば、変わっている
        self.write("a.md")
        self.send()
        self.write("a.md", "a.md\n")
        self.assert_changes(["a.md"])

    def test_file_removed_only_from_the_index_is_not_a_change(self):
        self.send()
        self.git("rm", "--cached", "a.md")
        self.assert_changes()

    def test_missing_commit_is_unknown_but_the_state_is_kept(self):
        self.send()
        record = self.read_record()
        record["snapshot"]["head"] = "0" * 40
        self.write_record(**record)
        self.assertEqual(self.changes(), self.UNKNOWN)
        self.assertEqual(
            self.read_record()["pending"]["head"], self.git_id("rev-parse", "HEAD")
        )
        self.note()
        self.assert_changes()

    def test_malformed_snapshot_is_unknown(self):
        head = self.git_id("rev-parse", "HEAD")
        for snapshot in (
            None,
            [],
            {},
            {"head": "HEAD", "files": {}},
            {"head": head},
            {"head": head, "files": {"a.md": 1}},
        ):
            with self.subTest(snapshot=snapshot):
                self.write_record(snapshot=snapshot)
                self.assertEqual(self.changes(), self.UNKNOWN)
                self.assertEqual(self.read_record()["pending"]["head"], head)

    def test_change_between_changes_and_note_appears_next_time(self):
        self.send()
        self.write("a.md", "first\n")
        self.assert_changes(["a.md"])
        self.write("a.md", "second\n")
        self.write("b.md")
        self.note()
        self.assert_changes(["a.md", "b.md"])

    def test_snapshot_is_kept_when_the_request_was_not_sent(self):
        self.send()
        snapshot = self.read_record()["snapshot"]
        self.write("a.md")
        self.assert_changes(["a.md"])
        self.assertEqual(self.read_record()["snapshot"], snapshot)
        self.assert_changes(["a.md"])

    def test_note_request_confirms_the_pending_state(self):
        before = self.write_record()
        code, _ = self.run_cli("note", "claude", "--request", "17", "--thread", "9")
        self.assertEqual(code, 0)
        self.assertEqual(
            self.read_record(),
            {
                **before,
                "thread": 9,
                "last_request": 17,
                "snapshot": before["pending"],
                "pending": None,
            },
        )

    def test_note_request_without_a_pending_state_drops_the_snapshot(self):
        self.send()
        self.note(2)
        self.assertEqual(self.read_record(), {"last_request": 2, "pending": None})
        self.assertEqual(self.changes(), self.UNKNOWN)

    def test_new_conversation_makes_the_changes_unknown(self):
        self.install_claude([self.session()])
        self.send()
        self.assertEqual(self.ensure_claude()[0], 0)
        self.assertNotIn("snapshot", self.read_record())
        self.assertEqual(self.changes(), self.UNKNOWN)

    def test_writes_nothing_to_git(self):
        def contents():
            return {
                path: (path.stat().st_mtime_ns, path.read_bytes())
                for path in (self.root / ".git").rglob("*")
                if path.is_file()
            }

        self.send()
        self.write("a.md")
        self.write("untracked.md")
        (self.root / "link").symlink_to("a.md")
        # 中身は同じで時刻だけが違うと、git status は index を書き直そうとする
        os.utime(self.root / "b.md", (1, 1))
        before = contents()
        self.assert_changes(["a.md", "link", "untracked.md"])
        self.note()
        self.assertEqual(contents(), before)

    def test_special_names(self):
        names = [
            "with space.md",
            "  lead.md",
            "日本語.md",
            "*.md",
            "[a].md",
            ":(top)x.md",
            "-w",
            '"quote".md',
            "back\\slash.md",
            "line\nbreak.md",
        ]
        self.send()
        for name in names:
            self.write(name)
        self.assert_changes(names)
        self.commit()
        self.assert_changes(names)

    def test_many_files_are_hashed_in_batches(self):
        self.send()
        names = [f"many/{number}.md" for number in range(7)]
        for name in names:
            self.write(name, name)
        with mock.patch.object(resident, "PATHS_PER_CALL", 3):
            self.assert_changes(names)
        self.assertEqual(
            self.read_record()["pending"]["files"],
            {name: self.git_id("hash-object", name) for name in names},
        )

    def test_work_area_and_ignored_files_are_excluded(self):
        self.write(".gitignore", "ignored.md\n")
        self.write(".temp/committed.md")
        self.commit()
        self.send()
        self.write("ignored.md")
        self.write(".temp/committed.md", "changed\n")
        self.write(".temp/untracked.md")
        self.write(".temporary/kept.md")
        self.write("docs/.temp/kept.md")
        expected = [".temporary/kept.md", "docs/.temp/kept.md"]
        self.assert_changes(expected)
        self.commit()
        self.assert_changes(expected)

    def test_rename_is_a_deletion_and_an_addition(self):
        self.send()
        self.git("mv", "a.md", "renamed.md")
        self.assert_changes(["renamed.md"], ["a.md"])
        self.commit()
        self.assert_changes(["renamed.md"], ["a.md"])

    def test_symlink_is_compared_by_its_target_text(self):
        link = self.root / "link"
        link.symlink_to("missing-1")
        self.send()
        self.commit()
        self.assert_changes()
        link.unlink()
        link.symlink_to("missing-2")
        self.assert_changes(["link"])
        link.unlink()
        link.symlink_to("a.md")
        self.send()
        self.write("a.md")
        self.assert_changes(["a.md"])

    def test_directory_replaced_by_a_symlink(self):
        self.send()
        (self.root / "docs").rename(self.root / "moved")
        (self.root / "docs").symlink_to("moved")
        self.assert_changes(["docs", "moved/c.md"], ["docs/c.md"])

    def test_file_replaced_by_a_directory(self):
        self.send()
        (self.root / "a.md").unlink()
        self.write("a.md/inner.md")
        self.assert_changes(["a.md/inner.md"], ["a.md"])

    def test_nested_repository_is_always_changed_until_it_is_gone(self):
        nested = self.root / "nested"
        self.init(nested)
        self.write("nested/x.md")
        self.commit(cwd=nested)
        self.send()
        self.assertEqual(self.read_record()["snapshot"]["files"], {"nested": None})
        self.assert_changes(["nested"])
        shutil.rmtree(nested)
        self.assert_changes(deleted=["nested"])
        self.send()
        self.assert_changes()

    def test_submodule_with_changes_is_always_changed(self):
        sub = self.root / "sub"
        self.init(sub)
        self.write("sub/x.md")
        self.commit(cwd=sub)
        self.commit()  # 入れ子のリポジトリが、サブモジュールとして commit に入る
        self.send()
        self.assert_changes()
        self.write("sub/x.md", "dirty\n")
        self.send()
        self.assert_changes(["sub"])
        shutil.rmtree(sub)
        self.assert_changes(deleted=["sub"])

    def assert_state_unavailable(self):
        """今の状態を求められないとき、分からないと返し、控えは残す。"""
        before = self.write_record()
        self.assertEqual(self.changes(), self.UNKNOWN)
        self.assertEqual(self.read_record(), {**before, "pending": None})

    def test_outside_a_git_repository(self):
        shutil.rmtree(self.root / ".git")
        self.assert_state_unavailable()

    def test_repository_without_a_commit(self):
        shutil.rmtree(self.root / ".git")
        self.init(self.root)
        self.assert_state_unavailable()

    def test_project_root_below_the_top_of_the_work_tree(self):
        self.root = self.root / "docs"
        self.record_file = self.root / ".temp/forge/review/resident_claude.json"
        self.assert_state_unavailable()

    def test_missing_git_command(self):
        (self.bin / "git").unlink()
        self.assert_state_unavailable()

    @unittest.skipIf(os.geteuid() == 0, "root は、読めないファイルを作れない")
    def test_unreadable_file(self):
        self.write("secret.md")
        (self.root / "secret.md").chmod(0)
        self.assert_state_unavailable()

    def test_path_that_is_not_utf8(self):
        # ファイルシステムが受け付けないことがあるので、git の出力を差し替える
        real = resident.run_git

        def fake(root, *args, **options):
            if args[0] == "status":
                return b"?? \xff.md\0"
            return real(root, *args, **options)

        with mock.patch.object(resident, "run_git", fake):
            self.assert_state_unavailable()

    def test_record_that_cannot_be_written_is_an_error(self):
        self.write(".temp", "file\n")
        with redirect_stderr(io.StringIO()):
            self.assertEqual(self.run_cli("changes", "claude")[0], 1)


class SourceTest(unittest.TestCase):
    def test_imports_only_the_standard_library_and_the_common_script(self):
        modules = set()
        for node in ast.walk(ast.parse(MODULE.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                modules.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                self.assertEqual(node.level, 0)
                modules.add(node.module.split(".")[0])
        self.assertEqual(modules - set(sys.stdlib_module_names), {"review_common"})


if __name__ == "__main__":
    unittest.main()
