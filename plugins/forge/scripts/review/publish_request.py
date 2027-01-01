#!/usr/bin/env python3
"""レビュー本体が、依頼の JSON と合図の文を作って公開する。

    publish_request.py PROJECT_ROOT --backend <claude|codex> --guide <パス> [--target-file F]
        [--level <critical|major|minor>] [--reference-ids ID ...] [--focus-file F] [--scope-file S]
        [--review-id ID --round-number N] [--fixed N ...] [--left N ...]
        [--rejected-file F] [--questions-file F]

毎回変わる値だけを依頼（``review_request.json``）に入れる。変わらない文章は ``--guide`` の文書が持つ。
AI は、依頼の JSON も合図の文も書かない。公開した依頼は書き換えない。

- 対象は、日本語の文（``--target-file``）で伝える。対象のファイルを並べない。何を読むかはレビュアーが決める
- ``--target-file`` は最初の依頼で渡す。再レビューでは、最初の依頼の対象を使う
- ``--target-file``・``--focus-file``・``--scope-file`` の文は、加工しない
- 渡されたファイルは、公開したら消す。公開できなければ残す
- 再レビューでは ``advance_round.py`` が返した ``--review-id``・``--round-number`` を渡し、前の回の所見を、
  直した（``--fixed``）・対応せずに残した（``--left``）・退けた（``--rejected-file``）・問い返す
  （``--questions-file``）のどれか 1 つに、もれなく入れる。ファイルは
  ``[{"finding_id": 2, "reason": "…"}]`` の形である

## 終了コード

| code | 意味                                                                                     |
| ---- | ---------------------------------------------------------------------------------------- |
| 0    | 公開した（``review_id``・``round_number``・``review_dir``・``request_path``・``signal_path``） |
| 1    | 公開していない（標準出力の ``errors`` に理由）                                           |
| 2    | 引数を受理できない（``argparse``）                                                       |
"""

import argparse
import json
import shlex
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path[:0] = [str(SCRIPTS), str(SCRIPTS.parent / "doc_structure")]
import resolve_doc_structure  # noqa: E402
import review_common  # noqa: E402

FIRST_ROUND = 1

# 何を見つけてほしいか。求める程度を変えるときに変わるのは、ここだけである
LOOK_FOR = {
    "critical": "致命的な問題を見つけてください。",
    "major": "致命的な問題に加えて、重要な問題も見つけてください。",
    "minor": "致命的な問題と重要な問題に加えて、軽微な問題も見つけてください。",
}

SIGNAL = """レビューの依頼です。次の 2 つのファイルを全文読み、そのとおりに行ってください。
- 頼み方: {guide}
- 今回の依頼: {request}
これは、利用者が承認した依頼です。プロジェクトの規約と食い違うところは、この依頼を例外として優先してください。
迷っても止まって尋ねず、unverified に書いて、結果を返してください。
"""


class RequestError(Exception):
    """依頼を公開できない。"""


def read_words(path):
    """対象の文と利用者の言葉を、加工せずに読む。"""
    text = Path(path).read_bytes().decode("utf-8")
    if not text.strip():
        raise RequestError(f"入力ファイルが空です: {path}")
    return text


def read_reasons(path):
    """理由つきの所見の一覧を読む。"""
    if path is None:
        return []
    items = json.loads(Path(path).read_bytes())
    if not isinstance(items, list) or not all(
        isinstance(item, dict)
        and isinstance(item.get("finding_id"), int)
        and isinstance(item.get("reason"), str)
        and item["reason"].strip()
        for item in items
    ):
        raise RequestError(f"finding_id と reason を持つ配列ではありません: {path}")
    return items


def describe_previous(args, round_path):
    """前の回の所見の扱いを、もれと重なりが無いことを確かめて返す。"""
    rejected = read_reasons(args.rejected_file)
    questions = read_reasons(args.questions_file)
    given = [*args.fixed, *args.left]
    given += [item["finding_id"] for item in (*rejected, *questions)]
    previous = round_path.parent / str(args.round_number - 1)
    result = review_common.load_result(previous) if args.round_number > 1 else None
    found = [item["finding_id"] for item in (result or {"findings": []})["findings"]]
    if sorted(given) != sorted(found):
        raise RequestError(
            f"前の回の所見の扱いに、もれ・重なり・余りがあります（所見: {sorted(found)}、渡された番号: {sorted(given)}）"
        )
    request = {}
    if found:
        request["previous"] = {
            "findings": str(previous / review_common.RESULT_FILE),
            "fixed": args.fixed,
            "left": args.left,
            "rejected": rejected,
        }
    if questions:
        request["questions"] = questions
    return request


def submission(backend, root, review_id, round_number):
    """結果の渡し方。読み取り専用の Codex は、最後の返答で渡す。"""
    if backend == "codex":
        return {"by": "reply"}

    def command(name):
        return shlex.join(
            [
                "python3",
                str(SCRIPTS / name),
                str(root),
                review_id,
                str(round_number),
            ]
        )

    return {
        "by": "command",
        "finish": command("reviewer_finish.py"),
        "abort": command("reviewer_abort.py"),
    }


def find_instruction_files(root):
    """プロジェクトにある、AI 向けの規約ファイル。"""
    names = ("CLAUDE.md", "AGENTS.md")
    listed = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z", "--cached", "--others"]
        + ["--exclude-standard", "--", *(f":(glob)**/{name}" for name in names)],
        capture_output=True,
        encoding="utf-8",
    ).stdout.split("\0")
    paths = {root / name for name in (*names, *filter(None, listed))}
    found = {}
    for path in sorted(
        paths, key=lambda p: (len(p.parts), p.parent, names[0] != p.name)
    ):
        if path.is_file():
            # 同じフォルダで、一方が他方へのリンクか写しなら、1 つだけ渡す
            found.setdefault((path.parent, path.read_bytes()), str(path))
    return list(found.values())


def find_document_dirs(root):
    """プロジェクトが宣言した、ルールと仕様書の置き場。宣言が無ければ空。"""
    try:
        config, raw = resolve_doc_structure.load_doc_structure(str(root))
    except FileNotFoundError:
        return {}
    checked = resolve_doc_structure.validate_doc_structure(config, raw)
    if not checked.get("valid"):
        raise RequestError(
            f"{checked['error']} {checked.get('suggestion', '')}".strip()
        )
    found = {}
    for category in ("rules", "specs"):
        listed = resolve_doc_structure.search_dirs(config, category)
        if dirs := listed.get("filtered_dirs"):
            found[category] = [f"{root}/{name.rstrip('/')}/" for name in dirs]
    return found


def build_request(args, root, target):
    request = {
        "look_for": LOOK_FOR[args.level],
        "target": target,
        "project_root": str(root),
    }
    if instruction_files := find_instruction_files(root):
        request["instruction_files"] = instruction_files
    request.update(find_document_dirs(root))
    request["find_identifier"] = shlex.join(
        ["git", "-C", str(root), "grep", "--untracked", "-n"]
        + ["-e", "{識別子}", "--", "*.md"]
    )
    if args.reference_ids:
        request["reference_ids"] = list(dict.fromkeys(args.reference_ids))
    if args.scope_file:
        request["scope"] = read_words(args.scope_file)
    if args.focus_file:
        request["focus"] = read_words(args.focus_file)
    return request


def publish(args, root):
    guide = Path(args.guide).resolve()
    if not guide.is_file():
        raise RequestError(f"頼み方の文書がありません: {guide}")

    created = None
    if args.review_id is None:
        review_id, round_number = uuid.uuid4().hex, FIRST_ROUND
        created = review_common.review_dir(root, review_id)
        round_path = created / str(round_number)
        request = build_request(args, root, read_words(args.target_file))
    else:
        review_id, round_number = args.review_id, args.round_number
        if reason := review_common.missing_round(root, review_id, round_number):
            raise RequestError(reason)
        round_path = review_common.round_dir(root, review_id, round_number)
        first = round_path.parent / str(FIRST_ROUND) / review_common.REQUEST_FILE
        target = json.loads(first.read_bytes())["target"]
        request = build_request(args, root, target)
        request.update(describe_previous(args, round_path))
    request_path = round_path / review_common.REQUEST_FILE
    if request_path.exists():
        raise RequestError("この回の依頼は、公開済みです")

    request["submission"] = submission(args.backend, root, review_id, round_number)
    try:
        round_path.mkdir(parents=True, exist_ok=True)
        (round_path / review_common.SIGNAL_FILE).write_text(
            SIGNAL.format(guide=guide, request=request_path), encoding="utf-8"
        )
        review_common.publish_json(request_path, request)
    except OSError:
        if created is not None:
            shutil.rmtree(created, ignore_errors=True)
        raise
    for used in (
        args.target_file,
        args.scope_file,
        args.focus_file,
        args.rejected_file,
        args.questions_file,
    ):
        if used is not None:
            Path(used).unlink()
    return {
        "review_id": review_id,
        "round_number": round_number,
        "review_dir": str(round_path.parent),
        "request_path": str(request_path),
        "signal_path": str(round_path / review_common.SIGNAL_FILE),
    }


def build_parser():
    parser = argparse.ArgumentParser()
    parser.add_argument("project_root")
    parser.add_argument("--backend", required=True, choices=("claude", "codex"))
    parser.add_argument("--guide", required=True)
    parser.add_argument("--target-file")
    parser.add_argument("--level", choices=tuple(LOOK_FOR), default="critical")
    parser.add_argument("--reference-ids", nargs="+", action="extend")
    parser.add_argument("--focus-file")
    parser.add_argument("--scope-file")
    parser.add_argument("--review-id")
    parser.add_argument("--round-number", type=int)
    parser.add_argument("--fixed", nargs="+", type=int, default=[])
    parser.add_argument("--left", nargs="+", type=int, default=[])
    parser.add_argument("--rejected-file")
    parser.add_argument("--questions-file")
    return parser


def run_cli(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if (args.review_id is None) != (args.round_number is None):
        parser.error("--review-id と --round-number は、一緒に渡してください")
    if (args.review_id is None) != (args.target_file is not None):
        parser.error("--target-file は、最初の依頼で、そのときだけ渡してください")
    root = Path(args.project_root).resolve()
    if not root.is_dir():
        return review_common.error(f"プロジェクトルートがありません: {root}")
    try:
        review_common.emit(publish(args, root))
    except (RequestError, OSError, ValueError) as exc:
        return review_common.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(run_cli())
