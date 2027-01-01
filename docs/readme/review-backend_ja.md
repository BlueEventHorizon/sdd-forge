# レビューに使う AI の選び方

`/forge:review` は、別の AI（常駐レビュアー）にレビューを頼む。使う AI は、Claude Code と Codex から選べる。

| 値       | 使う AI     | 特徴                                                                                                                                                          |
| -------- | ----------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `claude` | Claude Code | 既定。`/forge:review` を実行している AI と同じモデルを使う。ファイルを編集する道具を外して起動する。同じ系統の AI なので、同じ所を見落とすことがある          |
| `codex`  | Codex       | 別の系統の AI の目で見たいときに選ぶ。読み取り専用で起動する。文書検索のスキルを使わず、ファイルを直接探して読む。利用者の Codex の設定ファイルは書き換えない |

## 準備

どちらの AI でも、[CrossTalk](https://github.com/BlueEventHorizon/crosstalk-mcp)（MCP サーバー）が要る。導入と登録の手順は、CrossTalk の README を参照。登録する MCP サーバーの名前は `crosstalk` にする。

| 使う AI     | CrossTalk を登録する先 | 使えることが要るコマンド |
| ----------- | ---------------------- | ------------------------ |
| Claude Code | Claude Code            | `claude`                 |
| Codex       | Claude Code と Codex   | `codex`                  |

Codex を選ぶときも Claude Code に登録するのは、依頼する側が Claude Code だからである。

## 選び方

次の順で、最初にあるものを使う。

1. 引数 `--backend`（そのレビューだけ）
2. 設定ファイル `.claude/.forge.yaml` の `review.backend`（プロジェクトの既定）
3. `claude`

```yaml
# .claude/.forge.yaml（プロジェクトルートからのパス。無くてもよい）
review:
  backend: codex
```

選んだ AI が使えないときと、設定に誤りがあるときは、理由を示して止まる。別の AI に替えない。

## 設定の注意

- 以前の値 `agent-review` は無くなった。指定が残っていると止まるので、`claude` か `codex` に直すか、設定を消す
- `review` に書けるキーは `backend` だけである。ほかのキーがあると止まる。設定ファイルの誤りは、`--backend` を指定したときも止まる理由になる
- `.claude/.forge.yaml` は、YAML の一部の書き方だけを読む。アンカーとエイリアス（`&`・`*`）、複数行の文字列（`|`・`>`）、flow style（`[...]`・`{...}`）は使えない。含まれていると、ファイル全体を読めないものとしてエラーになる

文書検索の方法は、ここでは選ばない。[文書検索の導入と設定][setup-doc-link-ja]を参照。

[setup-doc-link-ja]: setup-doc-link_ja.md
