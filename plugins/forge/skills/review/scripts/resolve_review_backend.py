#!/usr/bin/env python3
"""常駐レビュアーに使う AI を、`claude` か `codex` の 1 つに決める。

    resolve_review_backend.py --project-root <パス> [--backend <値>]

次の順で、最初にあるものを採る。

1. `--backend`
2. `.claude/.forge.yaml` の `review.backend`
3. 既定の `claude`

標準出力は `{"backend": "claude", "source": "argument"}` の形である。`source` は `argument`・
`setting`・`default` のいずれかを取る。選んだ AI を実際に使えるかは、ここでは確かめない。

設定ファイルは、`--backend` があるときも読む。解析できない、`review` セクションが mapping でない、
`backend` 以外のキーがあるときは、既定値で補わずに失敗する。`--backend` があるときに問わないのは、
採らない `review.backend` の値だけである。

失敗は終了コード 1 と `{"errors": [...]}` で返す。指定された値そのものは `errors` に載せない。
"""

import argparse
import sys
from pathlib import Path

_SHARED_SCRIPTS = Path(__file__).resolve().parents[3] / "scripts"
sys.path[:0] = [str(_SHARED_SCRIPTS), str(_SHARED_SCRIPTS / "review")]

import forge_settings  # noqa: E402
from review_common import emit, error  # noqa: E402

BACKENDS = ("claude", "codex")
DEFAULT_BACKEND = "claude"
RETIRED_BACKEND = "agent-review"

SECTION = "review"
KEY = "backend"
SETTING_LABEL = f".claude/.forge.yaml の {SECTION}.{KEY}"


class BackendError(Exception):
    """使う AI を決められない。"""


def read_settings(root):
    """設定の `review` セクションを返す。読めない・知らないキーがあるときは失敗する。"""
    try:
        section = forge_settings.section(root, SECTION)
    except forge_settings.SettingsError as exc:
        raise BackendError(str(exc)) from exc
    unknown = sorted(key for key in section if key != KEY)
    if unknown:
        raise BackendError(
            f".claude/.forge.yaml の {SECTION} セクションに、知らないキーがあります: "
            f"{', '.join(unknown)}（書けるキーは {KEY} だけです）"
        )
    return section


def check_backend(value, label, remedy):
    """採った値が選べる値でなければ失敗する。``label`` は指定の場所、``remedy`` は直し方。"""
    if value == RETIRED_BACKEND:
        raise BackendError(f"{label} の {RETIRED_BACKEND} は廃止しました。{remedy}")
    if value not in BACKENDS:
        raise BackendError(
            f"{label} の値が誤りです。選べる値は {' か '.join(BACKENDS)} です"
        )


def resolve(root, argument):
    """使う AI と、その指定の場所を返す。"""
    section = read_settings(root)
    rewrite = f"{' か '.join(BACKENDS)} に書き換えてください"
    if argument is not None:
        check_backend(argument, "--backend", rewrite)
        return argument, "argument"
    if KEY in section:
        check_backend(
            section[KEY], SETTING_LABEL, f"{rewrite}（この設定を消してもかまいません）"
        )
        return section[KEY], "setting"
    return DEFAULT_BACKEND, "default"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--backend")
    parser.add_argument("--project-root", required=True)
    args = parser.parse_args(argv)

    root = Path(args.project_root)
    if not root.is_dir():
        return error(f"プロジェクトルートが実在しません: {args.project_root}")
    try:
        backend, source = resolve(root, args.backend)
    except BackendError as exc:
        return error(str(exc))
    emit({"backend": backend, "source": source})
    return 0


if __name__ == "__main__":
    sys.exit(main())
