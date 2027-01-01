---
doc_link_id: DLID-ct64b13ee182
---

# REQ-001 オーケストレータパターン要件 DLID-199njmm1vmsn

## 1. 背景 DLID-6wbsjebtgzdz

forge スキルは多くの作業工程を持つ（文書収集・分析・実行・確認・後処理）。
全てを単一のコンテキストで実行すると以下の問題が発生する（God-Skill 問題）:

1. **コンテキスト消費**: 長い SKILL.md + 参照文書 + 中間結果がコンテキストを圧迫する
2. **追従精度の低下**: 指示が長くなるほど AI が正確に追従しきれない
3. **並列処理の不可**: 独立した作業（コード探索・タスク実行等）を直列で実行せざるを得ない
4. **コンテキスト圧縮による消失**: 長時間セッションで中間結果が失われる

### 適用対象 DLID-cf9v4hahqs5p

オーケストレータ + 委譲の構造を採るスキル:

- `start-design` — 文書検索を query スキルへ、レビューを `review` へ、Skill ツールで委譲する
- `start-plan` — 文書検索を query スキルへ、レビューを `review` へ、Skill ツールで委譲する。実装戦略の策定は委譲せず、オーケストレータが行う。策定した主体が、戦略の根拠（読んだ文書とコード、気づいた食い違い）を持ったまま、利用者の承認とタスクの抽出を行うためである
- `start-implement` — Agent ツールでカスタム / 汎用 Agent へ委譲し、結果を return value で収集する
- `start-requirements` — ワークフロー文書側から query スキル・Agent へ委譲する
- `review` — 常駐レビュアー（文脈を保って続けて使う、別の AI の会話）に依頼し、返った所見を自分で確かめて、修正・再レビュー・終わりの判断まで進める

---

## 2. 要件 DLID-ytz307nbp2t6

### オーケストレータ設計 DLID-z95x19p40s6p

forge の user-invocable スキルはオーケストレータとして設計する。

- オーケストレータは全体の進行管理・判断分岐・ユーザー対話を担う
- 詳細な作業（レビュー実行・修正等）は、別のスキル・汎用 Agent・カスタム Agent に委譲する
- 文書検索（仕様書・ルール）は query スキルへ委譲する。オーケストレータが Skill ツールで直接呼び、間に Agent を挟まない。検索の途中で利用者への確認（索引の更新など）が要ることがあり、Agent の中からは確認を出せないためである
- オーケストレータの SKILL.md には「何を委譲するか」を書き、「どう実行するか」は書かない

### 参照文書の自己完結性 DLID-svjw8ytshy64

agent に渡す参照文書（ガイド・フォーマット定義等）は自己完結型とする。

- agent がその文書だけ読めば作業を自律実行できること
- 前提知識・外部コンテキストへの依存を排除すること
- `plugins/forge/docs/` に配置する（プロジェクト固有文書にオーバーライドされない真実）
- **例外**: 特定スキル専用の観点定義（他オーケストレーターが直接参照しない文書）は、当該スキルの `docs/` ディレクトリに配置してよい

### 並列実行可能な構造とデータの受け渡し DLID-1t4eyat3jpvp

独立した調査・実行工程は並列実行できる構造にする。

- コード探索・タスク実行は互いに独立
- 文書検索（仕様書・ルール）は並列実行の対象外である。オーケストレータが query スキルを順に呼ぶ（[オーケストレータ設計][DLID-z95x19p40s6p]）
- 各 agent は結果を return value として返す。結果の受け渡しに共有リソース・中間ファイルを使わないことで、共有リソースへの競合書き込みを防ぐ（並列 agent 出力契約）
- 書き込み系の agent が**担当範囲の成果物を編集すること自体は上記の対象外**。担当範囲の分離の方法は、当該スキルの要件が定める（`start-implement` は [REQ-034 並列実行][DLID-a2mpk1n5sdge]・[REQ-034 executor agent の制約][DLID-67va750s8sbq]）
- オーケストレータが全 agent の結果を収集・統合して次の工程に渡す

受け渡しの規定:

- **agent の return value 収集で受け渡す**。フェーズ間の中間成果物を共有するための永続領域は設けない
- **例外**: 1 回の処理の間だけ存在するデータは、識別値だけを渡し、script が書いた JSON のパスを読む型で受け渡す（[forge_agent_data_exchange_rules.md][forge-agent-data-exchange-rules]）。並列に起動する agent の結果の返却は、上記のとおり return value である
- **プロンプト経由のデータ受け渡しは最小限にする**。渡すのはパス・種別・フラグ等の構造化引数に限り、文書やコードの本文をプロンプトへ貼り付けない（agent は渡されたパスを自ら Read する）

### 文書フォーマットの選定基準 DLID-47mx8a943xcd

forge が生成・管理する文書のフォーマットは、文書の性質に応じて選定する。

- **JSON**: 機械的なパース・更新が必要な文書に使用する
  - 計画書（タスクID・優先度・依存関係・ステータス等、全て構造化データ）
  - `start-implement` がタスク選択・依存チェック・完了更新を確実に行うために構造化が必須。標準ライブラリ（`json`）だけで扱え、外部依存を持ち込まない
- **Markdown**: 自由記述・図表・コード例を含む文書に使用する
  - 要件定義書（ユーザーストーリー・ビジネスルール等の自然言語記述）
  - 設計書（mermaid フローチャート・アーキテクチャ図・シーケンス図・コード例）

JSON は機械処理の確実性を保証するが、mermaid 等の埋め込みに不向き。
Markdown は表現力が高いが、AI によるパースが不確実（テーブル列幅崩れ・`<br>` 改行等）。
文書の主要な消費者（機械 vs 人間）に応じて適切なフォーマットを選択する。

### 共通完了処理フロー DLID-cebcwgcfajye

文書生成系オーケストレーター（start-requirements, start-design, start-plan）は成果物作成後に以下の完了処理を実行する。

1. `/forge:review --files {差分ファイル} --auto` — AIレビュー+自動修正（対象はオーケストレーターが作成・変更したファイルのみ）
2. `/forge:update-db-specs` — ToC 更新
3. `/anvil:commit` — commit/push 確認

> **注記**: start-implement の完了処理は、[REQ-034 完了後の流れ][DLID-gvpe8h2qq3mj] が定める。

- 独立した finalize スキルは設けない。完了処理は各オーケストレーターが直接実行する
- review は `--auto` モードで実行し、人間レビューは review ワークフロー内で処理される

### ユーザー入力の解釈は AI が行う DLID-tadfv5fhkz3d

オーケストレーターが受け取るユーザー入力（コマンド引数等）の解釈は、スクリプトではなく AI が直接行う。

- ユーザー入力には自然言語が混在するため、リジッドなトークンパーサーでは対応できない
- 引数解析用のスクリプト（Python 等）を作成してはならない
- 不足・曖昧な引数は AskUserQuestion で補完する
- スクリプトは構造化データ（YAML/JSON）の処理に限定する

---

## 3. 適用対象 DLID-0wz5a4q3pg07

| スキル                                         | オーケストレータ化 | データの受け渡し方法（[並列実行可能な構造とデータの受け渡し][DLID-1t4eyat3jpvp]）                                                       |
| ---------------------------------------------- | ------------------ | --------------------------------------------------------------------------------------------------------------------------------------- |
| review                                         | 済み               | 依頼と結果を、CrossTalk の同じスレッドでやりとりする（[REQ-045 §6.1][dl-bkxb8e]）                                                       |
| start-design / start-plan / start-requirements | 済み               | 文書検索は query スキルの検索結果（関連する文書とセクションの DLID の一覧）。agent を起動する工程は agent の return value               |
| start-implement                                | 済み               | タスクコンテキストは識別値で渡し（script が書いた JSON を executor agent が読む）、結果は executor agent が return value の JSON で返す |

[forge-agent-data-exchange-rules]: ../../../rules/forge_agent_data_exchange_rules.md "e5a36c4dfd58 DLID-7zh3q09p2acs"
[DLID-z95x19p40s6p]: #オーケストレータ設計-dlid-z95x19p40s6p "054c07f8bfa3 DLID-z95x19p40s6p"
[DLID-67va750s8sbq]: ../../start-implement/requirements/REQ-034_start_implement_spec.md#executor-agent-の制約-dlid-67va750s8sbq "5989c255b369 DLID-67va750s8sbq"
[DLID-a2mpk1n5sdge]: ../../start-implement/requirements/REQ-034_start_implement_spec.md#並列実行-dlid-a2mpk1n5sdge "b6025a2bba31 DLID-a2mpk1n5sdge"
[DLID-gvpe8h2qq3mj]: ../../start-implement/requirements/REQ-034_start_implement_spec.md#完了後の流れ-dlid-gvpe8h2qq3mj "785c3aa10971 DLID-gvpe8h2qq3mj"
[DLID-1t4eyat3jpvp]: #並列実行可能な構造とデータの受け渡し-dlid-1t4eyat3jpvp "5026d793247b DLID-1t4eyat3jpvp"
[dl-bkxb8e]: ../../resident-reviewer/requirements/REQ-045_resident_reviewer_spec.md#61-依頼と結果は-crosstalk-で渡し合図だけを各-ai-の機能で出す "04dec64f097b dl-bkxb8e"
