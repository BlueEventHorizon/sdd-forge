---
doc_link_id: DLID-3bmft1apetsm
spec_type: requirement_basic
---

# REQ-016 agent-review バックエンド 要件定義書（全体） DLID-5jcxtvv9k65q

個々の要件は [REQ-036][req-036] に書く。

## 1. 背景と目的 DLID-qcs4gh1gyp7n

既定のレビューを開始するために、外部ツール、メッセージ DB、常駐セッションを準備する必要があると、プラグイン単体での利用が成立しない。

`agent-review` は、プラグインに同梱した read-only カスタム Agent `reviewer` をレビュー実行主体とし、外部依存なしでバックエンドの契約（可用性検査と `retains_context` の宣言。[REQ-013][req-013] FNC-1318）を満たす。ラウンドを越える状態を持たず、レビュー対象の変更、履歴の保存、常駐資源の管理を行わない。

reviewer の起動と所見の受け渡しは、レビュー本体が直接行う（[REQ-029][req-029]）。

## 2. スコープ DLID-24t8hs6x4ez5

### 対象 DLID-9b8a30w44dmn

- 可用性検査
- `reviewer` Agent が read-only であること（役割定義とツール制約）
- `retains_context` が `false` であることの申告

### 対象外 DLID-31vdqj9fys9h

- reviewer の起動、所見の書き出しと受け渡し（レビュー本体と REQ-029 の仕事）
- 所見を受けた対象ファイルの修正
- ラウンド間のセッション継続
- レビュー履歴の保存と復元
- 人間が常駐レビュアへ途中介入するための通信経路
- バックエンド間の自動フォールバック

## 3. 受け入れ基準 DLID-7h61zq90ga5t

1. 連続する 2 ラウンドで異なる `reviewer` Agent が起動され、Agent セッションが再利用されない
2. `reviewer` の役割定義が、成果物の変更・他の実行主体の起動・外部への書き込みを禁じており、`reviewer` が利用できるツールに編集専用の手段と他の実行主体を起動する手段が含まれていない
3. 可用性検査が `reviewer` の定義、read-only の役割指示、`reviewer` が呼ぶ script と読む文書が**意図どおり書かれ、揃っていること**を副作用なく確認し、不足を条件ごとに返す
4. `retains_context` が `false` と申告される
5. 可用性検査の後に DB、履歴ファイル、常駐セッションが作成されていない

## 4. 未確定事項 DLID-60fwetem8kfn

なし。

[req-013]: ../../forge/requirements/REQ-013_review_policy.md "c60428798072 DLID-yg0c67zs3zky"
[req-029]: ../../review/requirements/REQ-029_review_exchange.md "c0550380036d DLID-5vrs9fnet7de"
[req-036]: REQ-036_agent_review_backend_detail.md "ffe9809acbe2 dl-re23rf"
