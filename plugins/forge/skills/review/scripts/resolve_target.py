#!/usr/bin/env python3
"""よく使う対象を、レビュアーに伝える日本語の文にする。

    resolve_target.py --project-root R --output F [--diff | --branch [ベースのブランチ]]

- ``--diff``: まだ commit していない変更
- ``--branch``: 今のブランチの変更すべて。ベースを省略したら、統合先のブランチ（設定値・
  ``develop``・``main`` など）のうち、いちばん近くで分かれたものにする
- どちらも無いとき: まだ commit していない変更があれば ``--diff``、無ければ ``--branch`` と同じにする

文は ``--output`` に書き、``target`` として標準出力にも返す。変更の中身は調べず、ファイルも並べない。

## 終了コード

| code | 意味                                                                       |
| ---- | -------------------------------------------------------------------------- |
| 0    | 文を書いた（``target``）                                                   |
| 1    | 変更が無い・ベースが分からないなど（標準出力の ``errors`` に理由）         |
| 2    | 引数を受理できない（``argparse``）                                         |
"""

import argparse
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2] / "scripts/review")]
import analyze_branch_point  # noqa: E402
import review_common  # noqa: E402

UNCOMMITTED = "まだ commit していない変更すべて。新しく作ったファイルも含む"
BRANCH = (
    "今のブランチ{name}の変更すべて。`{base}` から分かれた後の commit と、"
    "まだ commit していない変更（新しく作ったファイルも）を含む"
)
NO_CHANGE = "レビューする変更がありません"


class TargetError(Exception):
    """対象を決められない。"""


def git(root, *args):
    done = subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, encoding="utf-8"
    )
    if done.returncode != 0:
        raise TargetError(f"git {args[0]} が失敗しました: {done.stderr.strip()}")
    return done.stdout.strip()


def has_uncommitted(root):
    """レビュー自身が使う ``.temp/`` は数えない。"""
    listed = git(
        root,
        *("status", "--porcelain", "--untracked-files=normal"),
        *("--", ".", ":(exclude).temp"),
    )
    return bool(listed)


def nearest_base(root):
    """統合先のブランチのうち、いちばん近くで分かれたもの。

    ほかのブランチは、今のブランチの親なのか、途中から作られたものなのかを、履歴から見分けられない。
    後者を選ぶと対象が黙って狭まるので、統合先が 1 つも無いときだけ候補にする。
    """
    found = analyze_branch_point.analyze(root)
    candidates = found.get("candidates") or []
    if not candidates:
        raise TargetError(
            found.get("error")
            or "ベースのブランチが見つかりません。名前を指定してください"
        )
    for candidate in candidates:
        if (
            candidate["is_configured"]
            or candidate["branch"] in analyze_branch_point.COMMON_BASE_NAMES
        ):
            return candidate["ref"]
    return next((c for c in candidates if c["ahead"] > 0), candidates[0])["ref"]


def describe_branch(root, base, uncommitted):
    if base is None:
        ref = nearest_base(root)
    else:
        ref = analyze_branch_point.resolve_ref(base, root)
        if ref is None:
            raise TargetError(f"ベースのブランチが見つかりません: {base}")
    if not uncommitted and git(root, "rev-list", "--count", f"{ref}..HEAD") == "0":
        raise TargetError(NO_CHANGE)
    name = git(root, "branch", "--show-current")
    return BRANCH.format(name=f" `{name}` " if name else "", base=ref)


def describe(root, diff, branch):
    uncommitted = has_uncommitted(root)
    if diff or (branch is None and uncommitted):
        if not uncommitted:
            raise TargetError(NO_CHANGE)
        return UNCOMMITTED
    return describe_branch(root, branch or None, uncommitted)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", required=True)
    parser.add_argument("--output", required=True)
    chosen = parser.add_mutually_exclusive_group()
    chosen.add_argument("--diff", action="store_true")
    chosen.add_argument("--branch", nargs="?", const="")
    args = parser.parse_args(argv)
    try:
        target = describe(Path(args.project_root).resolve(), args.diff, args.branch)
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(target, encoding="utf-8")
    except (TargetError, OSError) as exc:
        return review_common.error(str(exc))
    review_common.emit({"target": target})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
