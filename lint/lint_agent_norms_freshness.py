#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""reviewer・evaluator の定義に埋め込んだ共通規範の写しの鮮度契約テスト。

`plugins/forge/agents/reviewer.md` と `evaluator.md` の「共通の規範」の節は、全 target 種別に
共通の規範の原本から、`update-agent-norms` skill（`.claude/skills/update-agent-norms/`）が生成する写しで
ある。以下を検証し、原本を直したのに写しを作り直していないことを、CI / ローカルテストで検出する:

1. 定義の写しが、原本からの生成結果と同一であること
2. 写しの生成区間（マーカー）が、定義ごとに 1 組だけあること
3. 定義の写しが、review_target_types.md の §2 が挙げる共通の文書をすべて持つこと

実行:
    python3 -m unittest lint.lint_agent_norms_freshness -v
"""

import importlib.util
import unittest

from lint import REPO_ROOT

BUILD_SCRIPT = (
    REPO_ROOT
    / ".claude"
    / "skills"
    / "update-agent-norms"
    / "scripts"
    / "embed_agent_norms.py"
)

REBUILD_HINT = (
    "update-agent-norms skill を実行して、定義の写しを原本から作り直してください。"
)


def load_module():
    spec = importlib.util.spec_from_file_location("embed_agent_norms", BUILD_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestAgentNormsFreshness(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.embed = load_module()

    def test_each_agent_has_exactly_one_generated_block(self):
        for name in self.embed.AGENTS:
            text = (self.embed.PLUGIN_ROOT / "agents" / name).read_text(
                encoding="utf-8"
            )
            self.assertEqual(text.count(self.embed.BEGIN), 1, name)
            self.assertEqual(text.count(self.embed.END), 1, name)

    def test_embedded_norms_are_identical_to_generated(self):
        try:
            generated = self.embed.build()
        except self.embed.EmbedError as exc:
            self.fail(f"{exc}\n{REBUILD_HINT}")
        for path, text in generated.items():
            self.assertEqual(
                path.read_text(encoding="utf-8"),
                text,
                f"{path.relative_to(REPO_ROOT)} の共通規範の写しが、原本からの生成結果と"
                "一致しません。\n" + REBUILD_HINT,
            )

    def test_embedded_norms_have_every_common_document(self):
        common = self.embed.common_documents()
        self.assertGreater(len(common), 0)
        for name in self.embed.AGENTS:
            text = (self.embed.PLUGIN_ROOT / "agents" / name).read_text(
                encoding="utf-8"
            )
            for path in common:
                rel = path.relative_to(self.embed.PLUGIN_ROOT).as_posix()
                self.assertIn(
                    f"原本: `${{CLAUDE_PLUGIN_ROOT}}/{rel}`",
                    text,
                    f"{name} の写しに {rel} が無い。\n" + REBUILD_HINT,
                )


if __name__ == "__main__":
    unittest.main()
