---
doc_link_id: dl-re23rf
spec_type: requirement_detail
---

# REQ-036 agent-review バックエンド 要件定義書（個別） dl-a9t0sf

全体（背景・スコープ・受け入れ基準）は [REQ-016][req-016] に書く。

## 1. 機能要件 DLID-ty0msghbet5x

### 1.1 read-only レビュア [MANDATORY] DLID-mgtyz9cxn57a

実行主体は、レビュー判断だけを役割とするカスタム Agent `reviewer` である。`reviewer` は次の操作を行ってはならない。

- ファイルの作成、変更、削除
- git の index、commit、branch、remote の変更
- レビュー対象プロジェクトまたは外部サービスへの書き込み
- 修正コマンド、formatter、generator など、成果物を変更し得るコマンドの実行

対象と規範を読むためのファイル参照、検索、read-only な git 照会は許可する。所見は、`reviewer` 専用の script を介してだけ書き出す。

### 1.2 1 ラウンド 1 Agent [CRITICAL] DLID-mh9ffqf4s4fx

`reviewer` は、ラウンドごとに新しい Agent として起動される（起動するのはレビュー本体。REQ-029 FNC-302）。Agent は 1 ラウンドの結果を書き出した時点で役割を終え、次ラウンドへ再利用しない。

各ラウンドの `reviewer` は、そのラウンドで読む依頼と、そこから明示的に参照される対象・規範だけを根拠に判定する。前ラウンドの Agent コンテキストを暗黙に継承しない。

### 1.3 可用性検査 [MANDATORY] DLID-mq7ej90kpf23

バックエンドは依頼を公開する前に、次の条件を副作用なく検査する。

- カスタム Agent `reviewer` の定義を解決できる
- `reviewer` が read-only のツール制約と役割指示を持つ
- `reviewer` が呼ぶ script と読む文書が、プラグイン内に存在する

全条件を満たす場合だけ利用可能と返し、あわせて `retains_context` が `false` であることを申告する。不足がある場合は、条件ごとに利用者が読める説明を返し、Agent を起動しない。

### 1.4 履歴非対応 [CRITICAL] DLID-dqwr8a58ab1k

バックエンドはレビュー履歴を永続化しない。中断したレビューを同一 `review_id` で再開する経路を持たない。利用者がレビューの継続を求める場合、本体は新しい `review_id` で新規レビューを開始する。

## 2. 非機能要件 DLID-98tgf3rv1bwy

### 2.1 非永続性 [CRITICAL] DLID-8drr6mxazr7n

`agent-review` は、DB、ファイル上の履歴、常駐プロセス、再利用セッションを作成しない。可用性検査の後に、バックエンドが所有する資源を残さない。

### 2.2 外部依存の排除 [CRITICAL] DLID-79xpgntmyf5k

`agent-review` の成立条件は、forge プラグインとホストが提供するカスタム Agent 実行機能だけとする。端末多重化ツール、メッセージング基盤、常駐セッション、外部デーモンを前提にしない。

### 2.3 fail closed [MANDATORY] DLID-0drhsb4j2nsj

可用性、read-only 制約のいずれかを確認できない場合、利用可能として扱わない。理由を伴う利用不可として返す。

[req-016]: REQ-016_agent_review_backend.md "cbc1f87a8d3e DLID-3bmft1apetsm"
