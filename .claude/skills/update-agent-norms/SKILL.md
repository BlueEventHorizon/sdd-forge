---
name: update-agent-norms
description: |
  reviewer と evaluator の定義に埋め込んだ、全 target 種別に共通の規範の写しを、原本から作り直す。
  共通の規範（観点文書・重大度・比例性・エラー分類）の原本を直したとき、または共通の文書の一覧
  （review_target_types.md の §2）を直したときに使う。
  トリガー: "agent の規範を更新", "update agent norms", "reviewer の共通規範を再生成"
user-invocable: true
allowed-tools: Bash
argument-hint: ""
---

# update-agent-norms

`plugins/forge/agents/reviewer.md` と `plugins/forge/agents/evaluator.md` の「共通の規範」の節は、
全 target 種別に共通の文書の写しを持つ。写しは原本から生成する。直接編集しない。

## 実行フロー

### Step 1: 写しを生成する

```bash
python3 .claude/skills/update-agent-norms/scripts/embed_agent_norms.py
```

- 終了コード 0: 標準出力の JSON の `outputs` を控えて Step 2 へ進む
- それ以外: 標準出力の JSON の `errors` を報告して終了する（マーカーが無い、共通の文書を読めない等）

### Step 2: 完了報告

```
reviewer と evaluator の共通規範の写しを更新しました

- 原本: review_target_types.md §2 が挙げる共通の文書
- 出力: <outputs>
```

## Notes

- 共通の文書の一覧は `plugins/forge/docs/criteria/review_target_types.md` の §2 が持つ。この skill の
  script は一覧を持たず、同文書から読む
- 原本と定義の写しの一致は、`lint/lint_agent_norms_freshness.py`（lint）が検査する。共通の規範の原本を
  変えたら、本 skill を実行して、定義の変更を同じコミットに入れる
