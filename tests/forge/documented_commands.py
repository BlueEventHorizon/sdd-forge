"""SKILL.md に書かれた script の呼び方を取り出し、書かれたとおりに実行するための補助。

呼び方は ```bash のコードブロックに書かれた 1 行とする。`[--option …]` は任意の引数、`{…}` は
値に置き換える所である。`claude` と `codex` は偽のコマンドに差し替え、本物を起動しない。
"""

import json
import os
import re
import shutil
import subprocess
import sys

from tests import REPO_ROOT
from tests.forge.review.test_resident_reviewer import FAKE_CLAUDE, FAKE_CODEX

PLUGIN_ROOT = REPO_ROOT / "plugins" / "forge"

_BLOCK = re.compile(r"(?ms)^[ ]*```bash\n(.*?)^[ ]*```")
_OPTIONAL = re.compile(r"\[(--[a-z-]+)[^\]]*\]\s*")


def documented_lines(text):
    """bash のコードブロックに書かれた呼び方を、書かれた順に返す。"""
    return [
        line.strip()
        for block in _BLOCK.findall(text)
        for line in block.splitlines()
        if line.strip()
    ]


class CommandRunner:
    """呼び方を、一時のプロジェクトで実行する。"""

    def __init__(self, base, skill, root_name="sample"):
        self.root = base / root_name
        self.root.mkdir()
        self.bin = base / "bin"
        self.bin.mkdir()
        self.skill_dir = PLUGIN_ROOT / "skills" / skill
        self._executable("python3", f'#!/bin/sh\nexec "{sys.executable}" "$@"\n')
        (self.bin / "git").symlink_to(shutil.which("git"))
        for name, body in (("claude", FAKE_CLAUDE), ("codex", FAKE_CODEX)):
            self._executable(name, f"#!{sys.executable}\n{body}")
        self.set_state("claude", {"sessions": [], "statuses": {}})
        self.set_state("codex", {})

    def _executable(self, name, text):
        path = self.bin / name
        path.write_text(text, encoding="utf-8")
        path.chmod(0o755)

    def set_state(self, name, state):
        (self.bin / f"{name}.json").write_text(json.dumps(state), encoding="utf-8")

    def state(self, name):
        return json.loads((self.bin / f"{name}.json").read_text(encoding="utf-8"))

    def calls(self, name):
        path = self.bin / f"{name}.calls"
        if not path.exists():
            return []
        return [
            json.loads(line)["args"]
            for line in path.read_text(encoding="utf-8").splitlines()
        ]

    def materialize(self, line, values, keep):
        """``keep`` に挙げた任意の引数だけを残し、置き換える所をすべて値にする。"""
        line = _OPTIONAL.sub(
            lambda m: m.group(0).strip()[1:-1] + " " if m.group(1) in keep else "",
            line,
        )
        replacements = {
            "${CLAUDE_PLUGIN_ROOT}": str(PLUGIN_ROOT),
            "${CLAUDE_SKILL_DIR}": str(self.skill_dir),
            "${CLAUDE_PROJECT_DIR}": str(self.root),
            "${CLAUDE_SESSION_ID}": "session-1",
            **{f"{{{name}}}": value for name, value in values.items()},
        }
        pattern = "|".join(re.escape(key) for key in replacements)
        # 値の中身を、置き換える所と取り違えないよう、1 回で置き換える
        found = re.sub(pattern, lambda m: replacements[m.group(0)], line)
        rest = re.sub(pattern, "", line)
        if re.search(r"[{}\[\]]", rest):
            raise AssertionError(f"値を与えていない所がある: {line}")
        return found

    def run(self, line, values=None, keep=()):
        """呼び方を shell で実行し、(終了コード, 標準出力の JSON, 標準エラー) を返す。"""
        completed = subprocess.run(
            ["/bin/bash", "-c", self.materialize(line, values or {}, keep)],
            env={**os.environ, "PATH": str(self.bin)},
            capture_output=True,
            text=True,
        )
        try:
            payload = json.loads(completed.stdout)
        except ValueError:
            payload = None
        return completed.returncode, payload, completed.stderr
