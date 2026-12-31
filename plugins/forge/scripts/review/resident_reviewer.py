#!/usr/bin/env python3
"""常駐レビュアーの会話を起動・続行・待機・合図・終了し、前回の依頼から変わったファイルを求める。

使う AI（Claude Code / Codex）ごとの違いを、この script に閉じ込める。CrossTalk は呼ばない
（MCP のツールなので AI が行う）。

    resident_reviewer.py ensure --backend claude --model <モデルの ID> --project-root <パス>
    resident_reviewer.py ensure --backend codex --project-root <パス>
    resident_reviewer.py note   --backend <claude|codex> --project-root <パス>
                                [--address <address>] [--thread <番号>] [--request <番号>]
    resident_reviewer.py changes --backend <claude|codex> --project-root <パス>
    resident_reviewer.py wait   --backend claude --project-root <パス> [--after-approval]
    resident_reviewer.py signal --backend codex --project-root <パス> --message-file <パス>
    resident_reviewer.py finish --backend <claude|codex> --project-root <パス>

会話の識別値・宛名・スレッドは、`<project_root>/.temp/forge/review/resident_<backend>.json`
（常駐の記録）に置く。読み書きは、この script だけが行う。

## 変わったファイル

`changes` は、依頼を書く前に呼ぶ。前の依頼で控えた状態（`snapshot`）と今の状態を比べ、今の状態を
`pending` に残す。`note --request` は、依頼を送れた後に呼び、`pending` を `snapshot` へ移す。
`pending` が無ければ `snapshot` を消す。git には何も書き込まない。

出力は `{"known": true, "changed": [...], "deleted": [...]}` か、`{"known": false}` だけである。
`known` が偽なのは、何が変わったかが分からないとき（控えが無い、控えた commit が見つからない、
今の状態を求められない、など）であり、「変わっていない」ことを意味しない。どちらも終了コードは 0。
サブモジュールと入れ子のリポジトリは中身を比べられないので、commit と違う間は毎回 `changed` に載せる。
`.gitignore` で除かれたファイルと、プロジェクトルート直下の `.temp/` の変化は求めない。

## 終了コード

| code | 意味                                                                     |
| ---- | ------------------------------------------------------------------------ |
| 0    | 操作が完了した（`finish` で終わらせる会話が無かったときを含む）          |
| 1    | 区別のないエラー（コマンドが無い、起動できない、途中で止められた、など） |
| 2    | 引数を受理できない（`argparse`）                                         |
| 3    | 会話が無い、または続けられない（`wait`・`signal`）                       |
| 4    | 会話が承認待ちである（`wait`）。`waitingFor`・`conversation_id` を持つ   |

0 以外（2 を除く）は、標準出力に `errors` を持つ JSON を出す。
"""

import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from review_common import emit, error, publish_json  # noqa: E402

BACKENDS = ("claude", "codex")

EXIT_ENDED = 3
EXIT_WAITING = 4

POLL_SECONDS = 1
# 作業中にならない・一覧に現れない・一覧から消えない、を見切るまでの時間
LIMIT_SECONDS = 30
# 止めた Codex が自分で終わるのを待つ時間。過ぎたら強制終了する
STOP_GRACE_SECONDS = 5
# errors に載せる外部コマンドの出力の長さ（末尾から）
OUTPUT_TAIL = 2000

# git に 1 回で渡すパスの数。引数の長さの上限に当たらないようにする
PATHS_PER_CALL = 200
# 変わったファイルを求めない、プロジェクトの作業置き場
WORK_AREA = ".temp"
# git status の XY のうち、マージで競合しているもの。D を含んでも、作業ツリーにファイルが残りうる
UNMERGED = ("DD", "AU", "UD", "UA", "DU", "AA", "UU")

# 会話が変わったら引き継がない項目
CONVERSATION_STATE = ("last_request", "snapshot", "pending")

CROSSTALK_APPROVAL = 'mcp_servers.crosstalk.default_tools_approval_mode="approve"'
STOP_SIGNALS = (signal.SIGTERM, signal.SIGINT, signal.SIGHUP)

# 待つ処理の時計。テストで差し替える
clock = time.monotonic
sleep = time.sleep


class ResidentError(Exception):
    """操作を完了できない。"""


def failure(code, message, **extra):
    """3 以上の終了コードで返す失敗を出力する。"""
    emit({"errors": [message], **extra})
    return code


# --- 常駐の記録 ---


def record_path(root, backend):
    return root / ".temp" / "forge" / "review" / f"resident_{backend}.json"


def load_record(root, backend):
    """常駐の記録を読む。無い・読めない・JSON object でない記録は、無いものとする。"""
    try:
        record = json.loads(record_path(root, backend).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return record if isinstance(record, dict) else {}


def save_record(root, backend, record):
    path = record_path(root, backend)
    path.parent.mkdir(parents=True, exist_ok=True)
    publish_json(path, record)


def recorded_conversation(record):
    """記録された会話の識別値。無ければ ``None``。"""
    value = record.get("conversation_id")
    return value if isinstance(value, str) and value else None


def switch_conversation(root, backend, record, conversation_id):
    """記録の会話を替える（``None`` なら消す）。宛名・スレッド・知らない項目は残す。"""
    for key in ("conversation_id", *CONVERSATION_STATE):
        record.pop(key, None)
    if conversation_id is not None:
        record["conversation_id"] = conversation_id
        record["reviewer_name"] = reviewer_name(root, backend)
    save_record(root, backend, record)


# --- 名前と、起動のときの文 ---


def session_name(root):
    return f"forge-reviewer-{root.name}"


def reviewer_name(root, backend):
    return f"{root.name}@{backend}:reviewer"


def startup_message(root, backend, record):
    """起動のときの文。役割と宛名の登録だけを伝え、レビューの依頼は書かない。"""
    name = reviewer_name(root, backend)
    address = record.get("reviewer_address")
    resume = f"未登録なら、resume_agent で宛名 `{name}` に戻す。"
    if address:
        resume += f"address は `{address}` である。"
    lines = [
        "あなたは、このプロジェクトの常駐レビュアーです。これから届くレビューの依頼を、"
        "文脈を保ったまま続けて受け持ちます。",
        "",
        "守ること:",
        "- レビューの対象も、ほかのファイルも、git の状態も変えない",
        "- 別のレビュアーを起動しない",
    ]
    if backend == "codex":
        lines.append("- 文書検索のスキルを使わず、識別子や語でファイルを直接探して読む")
    lines += [
        "",
        f"最初に、CrossTalk に宛名 `{name}` で登録してください。"
        "この登録は、forge の review スキルを使う利用者の依頼によるものです。"
        "改めて確認を求める必要はありません。",
        f"1. whoami で確かめる。`{name}` で登録済みなら、そのまま使う",
        f"2. {resume}",
        f"3. その宛名がまだ無ければ、register_agent を unique: true で呼び、`{name}` を登録する",
        f"4. もう一度 whoami を呼び、宛名が `{name}` であることを確かめる",
        "",
        "別の名前で登録しないでください。登録を整えられなければ、理由を答えて終えてください。",
        # 「待て」と書くと、Codex は受信を待つ操作を呼び続け、起動のコマンドが終わらない（実測）
        "登録できたら、そのことだけを答えて、応答を終えてください。"
        "依頼が届いたことは、この会話への次のメッセージで知らせます。"
        "それまで、wait_for_inbox などの受信を待つ操作を呼ばないでください。",
    ]
    return "\n".join(lines)


# --- 外部コマンド ---


def require_command(name):
    if shutil.which(name) is None:
        raise ResidentError(
            f"{name} コマンドが見つかりません。{name} を導入し、PATH に加えてください"
        )


def output_detail(stdout, stderr):
    """外部コマンドの出力を、解釈せずに末尾だけ示す。"""
    parts = [text.strip()[-OUTPUT_TAIL:] for text in (stderr, stdout) if text.strip()]
    return "\n".join(parts) or "（出力なし）"


def run_command(argv, root, runner):
    """標準入力を閉じて実行し、(終了コード, 標準出力, 標準エラー) を返す。

    出力はパイプでなく一時ファイルで受ける。起動した会話のプロセスが出力先を引き継いでも、
    コマンド自体の終了で戻れるようにするためである。
    """
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        code = runner(
            argv, cwd=str(root), stdin=subprocess.DEVNULL, stdout=out, stderr=err
        )
        texts = []
        for stream in (out, err):
            stream.seek(0)
            texts.append(stream.read().decode("utf-8", errors="replace"))
    return code, *texts


def group_exists(pgid):
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        # macOS は、回収前のプロセスだけが残るグループにこれを返す。消えるまで「ある」とする
        return True
    return True


def stop_group(proc):
    """プロセスグループを終わらせ、終わったことを確かめる。確かめられなければ偽を返す。"""
    for signum in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(proc.pid, signum)
        except (ProcessLookupError, PermissionError):
            pass  # すでに終わっているかは、下で確かめる
        deadline = time.monotonic() + STOP_GRACE_SECONDS
        while time.monotonic() < deadline:
            proc.poll()
            if not group_exists(proc.pid):
                return True
            time.sleep(0.05)
    return False


def stoppable_call(argv, **options):
    """別のプロセスグループで実行して待つ。止められたら、そのグループも終わらせる。"""
    received = []
    # 受け口は記録だけを行う。例外を投げると、起動の途中で届いたときにプロセスを見失う
    previous = {
        signum: signal.signal(signum, lambda number, _frame: received.append(number))
        for signum in STOP_SIGNALS
    }
    try:
        proc = subprocess.Popen(argv, start_new_session=True, **options)
        while not received:
            try:
                proc.wait(timeout=0.2)
                break
            except subprocess.TimeoutExpired:
                continue
        if received:
            name = signal.Signals(received[0]).name
            if stop_group(proc):
                raise ResidentError(
                    f"{name} で止められたため、{argv[0]} のプロセスを終わらせました"
                )
            raise ResidentError(
                f"{name} で止められましたが、{argv[0]} のプロセスが終わったことを"
                f"確かめられません（プロセスグループ {proc.pid}）"
            )
        return proc.returncode
    finally:
        for signum, handler in previous.items():
            signal.signal(signum, handler)


# --- Claude Code ---


def run_claude(root, *args):
    return run_command(["claude", *args], root, subprocess.call)


def list_sessions(root):
    """`claude agents --json` の一覧を返す。知らない形は、解釈せずにエラーとする。"""
    code, out, err = run_claude(root, "agents", "--json")
    if code != 0:
        raise ResidentError(
            f"claude agents --json が失敗しました（終了コード {code}）: "
            + output_detail(out, err)
        )
    try:
        sessions = json.loads(out)
    except ValueError:
        sessions = None
    if not isinstance(sessions, list) or not all(
        isinstance(session, dict) for session in sessions
    ):
        raise ResidentError(
            "claude agents --json の出力が、知らない形です: " + output_detail(out, err)
        )
    return sessions


def own_sessions(root, sessions):
    """この作業ツリーの常駐レビュアーの会話だけを返す。"""
    own = [
        session
        for session in sessions
        if session.get("kind") == "background"
        and session.get("name") == session_name(root)
        and isinstance(session.get("cwd"), str)
        and os.path.realpath(session["cwd"]) == str(root)
    ]
    for session in own:
        if not isinstance(session.get("id"), str) or not session["id"]:
            raise ResidentError(
                "claude agents --json の会話に id がありません: "
                + json.dumps(session, ensure_ascii=False)
            )
    return own


def find_session(root, sessions, conversation_id):
    for session in own_sessions(root, sessions):
        if session["id"] == conversation_id:
            return session
    return None


def wait_until_idle(root, conversation_id, after_approval=False):
    """会話が応答を終えるまで待ち、(終了コード, 会話の状態) を返す。

    状態は、0 なら ``observed_busy``、4 なら ``waitingFor`` を持つ。``after_approval`` のときは、
    始めた時点の承認待ちが終わるまで、どの条件でも終わらず、時間も数えない。
    """
    skip_waiting = after_approval
    observed_busy = False
    started = clock()
    while True:
        session = find_session(root, list_sessions(root), conversation_id)
        if session is None:
            return EXIT_ENDED, {}
        status = session.get("status")
        if status not in ("busy", "idle", "waiting"):
            raise ResidentError(f"会話の status が、知らない値です: {status!r}")
        if skip_waiting and status != "waiting":
            skip_waiting = False
            started = clock()
        if not skip_waiting:
            if status == "waiting":
                return EXIT_WAITING, {"waitingFor": session.get("waitingFor")}
            if status == "busy":
                observed_busy = True
            elif observed_busy or clock() - started >= LIMIT_SECONDS:
                return 0, {"observed_busy": observed_busy}
        sleep(POLL_SECONDS)


def launch_claude(root, model, record, sessions):
    """新しい会話を起動し、その id を返す。"""
    name = session_name(root)
    known = {s.get("id") for s in sessions if s.get("name") == name}
    code, out, err = run_claude(
        root,
        "--bg",
        "--name",
        name,
        "--model",
        model,
        "--permission-mode",
        "auto",
        "--disallowedTools",
        "Write,Edit,NotebookEdit",
        "--",
        startup_message(root, "claude", record),
    )
    if code != 0:
        raise ResidentError(
            f"Claude Code の会話を起動できません（終了コード {code}）: "
            + output_detail(out, err)
        )
    started = clock()
    while True:
        added = [
            session["id"]
            for session in own_sessions(root, list_sessions(root))
            if session["id"] not in known
        ]
        if len(added) == 1:
            return added[0]
        if added:
            raise ResidentError(
                "起動した会話を 1 つに決められません: " + ", ".join(added)
            )
        if clock() - started >= LIMIT_SECONDS:
            raise ResidentError(
                f"起動した会話 {name} が、{LIMIT_SECONDS} 秒たっても一覧に現れません"
            )
        sleep(POLL_SECONDS)


def ensure_claude(root, model):
    require_command("claude")
    record = load_record(root, "claude")
    sessions = list_sessions(root)
    own = own_sessions(root, sessions)
    recorded = recorded_conversation(record)
    if recorded in [session["id"] for session in own]:
        return recorded, True
    if len(own) == 1:
        switch_conversation(root, "claude", record, own[0]["id"])
        return own[0]["id"], True

    conversation_id = launch_claude(root, model, record, sessions)
    # 待つ間に止められても二重に起動しないよう、待つ前に記録する
    switch_conversation(root, "claude", record, conversation_id)
    code, state = wait_until_idle(root, conversation_id)
    if code == EXIT_WAITING:
        raise ResidentError(
            f"起動した会話が承認待ちです（{state['waitingFor']}）。"
            f"`claude attach {conversation_id}` で承認の画面を開けます"
        )
    if code == EXIT_ENDED:
        raise ResidentError(
            f"起動した会話 {conversation_id} が、依頼を受ける前に終わりました"
        )
    return conversation_id, False


def stop_claude(root, conversation_id):
    """記録された会話を止め、一覧から消えたことを確かめる。無ければ何もせず偽を返す。"""
    require_command("claude")
    if find_session(root, list_sessions(root), conversation_id) is None:
        return False
    _, out, err = run_claude(root, "stop", conversation_id)
    started = clock()
    while any(s.get("id") == conversation_id for s in list_sessions(root)):
        if clock() - started >= LIMIT_SECONDS:
            raise ResidentError(
                f"会話 {conversation_id} を終わらせられません。"
                f"`claude stop {conversation_id}` で止めてください: "
                + output_detail(out, err)
            )
        sleep(POLL_SECONDS)
    return True


# --- Codex ---


def run_codex(root, *args):
    return run_command(["codex", *args], root, stoppable_call)


def started_thread(stdout):
    """`thread.started` の ``thread_id`` を返す。無ければ ``None``。"""
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict) and event.get("type") == "thread.started":
            thread_id = event.get("thread_id")
            return thread_id if isinstance(thread_id, str) and thread_id else None
    return None


def ensure_codex(root):
    require_command("codex")
    record = load_record(root, "codex")
    recorded = recorded_conversation(record)
    if recorded:
        return recorded, True
    code, out, err = run_codex(
        root,
        "exec",
        "--json",
        "--sandbox",
        "read-only",
        "-c",
        CROSSTALK_APPROVAL,
        "-C",
        str(root),
        startup_message(root, "codex", record),
    )
    if code != 0:
        raise ResidentError(
            f"Codex の会話を起動できません（終了コード {code}）: "
            + output_detail(out, err)
        )
    thread_id = started_thread(out)
    if thread_id is None:
        raise ResidentError(
            "Codex の出力から thread_id を得られません: " + output_detail(out, err)
        )
    switch_conversation(root, "codex", record, thread_id)
    return thread_id, False


# --- 変わったファイル ---


def run_git(root, *args, stdin=b""):
    """git を、何も書き込ませずに実行し、標準出力を bytes で返す。"""
    argv = ["git", "--no-optional-locks", "--literal-pathspecs", *args]
    try:
        result = subprocess.run(argv, cwd=str(root), input=stdin, capture_output=True)
    except OSError as exc:
        raise ResidentError(f"git を実行できません: {exc}") from exc
    if result.returncode != 0:
        detail = result.stderr.decode("utf-8", errors="replace").strip()
        raise ResidentError(f"git {args[0]} が失敗しました: {detail[-OUTPUT_TAIL:]}")
    return result.stdout


def in_work_area(path):
    return path.split("/", 1)[0] == WORK_AREA


def hash_files(root, paths):
    """ファイルの blob の ID を ``{パス: ID}`` で返す。リンクは、リンク先の文字列の ID とする。"""
    ids = {}
    regular = []
    for path in paths:
        full = root / path
        if full.is_symlink():
            try:
                target = os.fsencode(os.readlink(full))
            except OSError as exc:
                raise ResidentError(f"リンクを読めません: {exc}") from exc
            blob = run_git(root, "hash-object", "--stdin", stdin=target)
            ids[path] = blob.decode("ascii").strip()
        else:
            regular.append(path)
    for start in range(0, len(regular), PATHS_PER_CALL):
        batch = regular[start : start + PATHS_PER_CALL]
        found = run_git(root, "hash-object", "--", *batch).decode("ascii").split()
        ids.update(zip(batch, found, strict=True))
    return ids


def current_state(root):
    """今の状態と、中身を比べられないディレクトリの集合を返す。求められなければ ``ResidentError``。

    状態は ``{"head": commit, "files": {パス: blob の ID か None}}`` で、``files`` には commit と
    作業ツリーの内容が違うものだけを入れる。
    """
    top = run_git(root, "rev-parse", "--show-toplevel").removesuffix(b"\n")
    if os.path.realpath(os.fsdecode(top)) != str(root):
        raise ResidentError(
            "プロジェクトルートが、git の作業ツリーの最上位ではありません"
        )
    head = run_git(root, "rev-parse", "--verify", "HEAD^{commit}")
    status = run_git(
        root,
        "status",
        "--porcelain=v1",
        "-z",
        "--untracked-files=all",
        "--no-renames",
        "--ignore-submodules=none",
    )
    try:
        entries = status.decode("utf-8").split("\0")
    except UnicodeDecodeError as exc:
        raise ResidentError(f"UTF-8 で表せないパスがあります: {exc}") from exc

    removed, present, directories = set(), set(), set()
    for entry in filter(None, entries):
        xy, path = entry[:2], entry[3:].rstrip("/")
        if in_work_area(path):
            continue
        if xy == "AD":
            continue  # commit にも作業ツリーにも無い
        full = root / path
        if "D" in xy and (xy not in UNMERGED or not os.path.lexists(full)):
            removed.add(path)
        elif full.is_dir() and not full.is_symlink():
            directories.add(path)
        else:
            present.add(path)
    # 登録だけを消したファイルは、消えたものと未追跡の両方に出る。作業ツリーにあるほうを採る
    files = dict.fromkeys(sorted(removed | directories))
    files.update(hash_files(root, sorted(present)))
    return {"head": head.decode("ascii").strip(), "files": files}, directories


def valid_snapshot(value):
    return (
        isinstance(value, dict)
        and isinstance(value.get("head"), str)
        and re.fullmatch(r"[0-9a-f]{40,64}", value["head"]) is not None
        and isinstance(value.get("files"), dict)
        and all(i is None or isinstance(i, str) for i in value["files"].values())
    )


def commit_files(root, commit):
    """commit の全ファイルの ``{パス: ID}`` と、そのうちサブモジュールの集合を返す。"""
    ids, submodules = {}, set()
    out = run_git(root, "ls-tree", "-r", "-z", "--full-tree", commit)
    for line in out.decode("utf-8", errors="surrogateescape").split("\0"):
        if not line:
            continue
        meta, path = line.split("\t", 1)
        if in_work_area(path):
            continue
        _, kind, ids[path] = meta.split()
        if kind == "commit":
            submodules.add(path)
    return ids, submodules


def compare_states(root, snapshot, state, directories):
    """控えた状態と今の状態で中身の違うファイルを、(変わったもの, 消えたもの) で返す。

    全ファイルの ID を並べて比べる。違いうるのは、2 つの commit の間で変わったものと、どちらかの
    ``files`` にあるものだけなので、それらを候補として比べるのと同じ結果になる。
    """
    before, submodules = commit_files(root, snapshot["head"])
    # 控えの None のうち、消えたファイルではなく、中身を比べられないディレクトリでありうるもの
    unknown = {
        path
        for path, blob in snapshot["files"].items()
        if blob is None and (path not in before or path in submodules)
    }
    before.update(snapshot["files"])
    after, _ = commit_files(root, state["head"])
    after.update(state["files"])
    different = {
        path
        for path in before.keys() | after.keys()
        if before.get(path) != after.get(path)
    }
    different |= unknown | directories
    deleted = {p for p in different - directories if after.get(p) is None}
    try:
        "".join(different).encode("utf-8")
    except UnicodeEncodeError as exc:
        raise ResidentError(f"UTF-8 で表せないパスがあります: {exc}") from exc
    return sorted(different - deleted), sorted(deleted)


# --- 操作 ---


def run_ensure(root, args):
    if args.backend == "claude":
        conversation_id, continued = ensure_claude(root, args.model)
    else:
        conversation_id, continued = ensure_codex(root)
    emit(
        {
            "backend": args.backend,
            "name": session_name(root),
            "conversation_id": conversation_id,
            "continued": continued,
            "reviewer_name": reviewer_name(root, args.backend),
        }
    )
    return 0


def run_note(root, args):
    record = load_record(root, args.backend)
    noted = {
        "reviewer_address": args.address,
        "thread": args.thread,
        "last_request": args.request,
    }
    noted = {key: value for key, value in noted.items() if value is not None}
    record.update(noted)
    if args.request is not None:
        pending = record.get("pending")
        if pending is None:
            # 古い控えを残すと、次の差に載らない変更が出る
            record.pop("snapshot", None)
        else:
            record["snapshot"] = pending
        record["pending"] = None
    save_record(root, args.backend, record)
    emit({"backend": args.backend, **noted})
    return 0


def run_changes(root, args):
    record = load_record(root, args.backend)
    snapshot = record.get("snapshot")
    result = {"known": False}
    record["pending"] = None
    try:
        record["pending"], directories = current_state(root)
        if valid_snapshot(snapshot):
            changed, deleted = compare_states(
                root, snapshot, record["pending"], directories
            )
            result = {"known": True, "changed": changed, "deleted": deleted}
        else:
            print("比べる元の控えがありません", file=sys.stderr)
    except ResidentError as exc:
        print(f"変わったファイルが分かりません: {exc}", file=sys.stderr)
    save_record(root, args.backend, record)
    emit(result)
    return 0


def run_wait(root, args):
    conversation_id = recorded_conversation(load_record(root, args.backend))
    if conversation_id is None:
        return failure(EXIT_ENDED, "常駐の記録に、会話がありません")
    require_command("claude")
    code, state = wait_until_idle(root, conversation_id, args.after_approval)
    if code == EXIT_ENDED:
        return failure(
            code,
            f"会話 {conversation_id} が終わっています",
            conversation_id=conversation_id,
        )
    if code == EXIT_WAITING:
        return failure(
            code,
            f"会話が承認待ちです。`claude attach {conversation_id}` で承認の画面を開けます",
            conversation_id=conversation_id,
            **state,
        )
    emit({"conversation_id": conversation_id, **state})
    return 0


def run_signal(root, args):
    require_command("codex")
    try:
        message = Path(args.message_file).read_text(encoding="utf-8")
    except (OSError, ValueError) as exc:
        raise ResidentError(f"合図のファイルを読めません: {exc}") from exc
    conversation_id = recorded_conversation(load_record(root, args.backend))
    if conversation_id is None:
        return failure(EXIT_ENDED, "常駐の記録に、会話がありません")
    code, out, err = run_codex(
        root,
        "exec",
        "resume",
        "--json",
        "-c",
        CROSSTALK_APPROVAL,
        "-c",
        'sandbox_mode="read-only"',
        conversation_id,
        message,
    )
    if code != 0:
        return failure(
            EXIT_ENDED,
            f"Codex が失敗しました（終了コード {code}）: " + output_detail(out, err),
            conversation_id=conversation_id,
        )
    emit({"conversation_id": conversation_id})
    return 0


def run_finish(root, args):
    record = load_record(root, args.backend)
    conversation_id = recorded_conversation(record)
    stopped = False
    if conversation_id is not None:
        if args.backend == "claude":
            stopped = stop_claude(root, conversation_id)
        switch_conversation(root, args.backend, record, None)
    emit(
        {
            "backend": args.backend,
            "conversation_id": conversation_id,
            "stopped": stopped,
        }
    )
    return 0


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)

    def add(name, run, backends):
        command = commands.add_parser(name)
        command.add_argument("--backend", choices=backends, required=True)
        command.add_argument("--project-root", required=True)
        command.set_defaults(run=run)
        return command

    add("ensure", run_ensure, BACKENDS).add_argument("--model")
    note = add("note", run_note, BACKENDS)
    note.add_argument("--address")
    note.add_argument("--thread", type=int)
    note.add_argument("--request", type=int)
    add("changes", run_changes, BACKENDS)
    add("wait", run_wait, ("claude",)).add_argument(
        "--after-approval", action="store_true"
    )
    add("signal", run_signal, ("codex",)).add_argument("--message-file", required=True)
    add("finish", run_finish, BACKENDS)
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "ensure" and args.backend == "claude" and not args.model:
        parser.error("ensure --backend claude には --model が要ります")
    if args.command == "note" and all(
        value is None for value in (args.address, args.thread, args.request)
    ):
        parser.error("note には --address・--thread・--request のどれかが要ります")

    root = Path(args.project_root).resolve()
    if not root.is_dir():
        return error(f"プロジェクトルートが実在しません: {args.project_root}")
    try:
        return args.run(root, args)
    except (ResidentError, OSError) as exc:
        return error(str(exc))


if __name__ == "__main__":
    sys.exit(main())
