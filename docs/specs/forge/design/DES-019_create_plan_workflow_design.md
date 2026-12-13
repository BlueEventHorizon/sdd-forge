---
doc_link_id: DLID-1585cw3yt8pa
---

# DES-019 forge 計画書作成ワークフロー 設計書 DLID-5jfwvf0xktz2

## 1. 概要 DLID-10n4ke3bkt22

`/forge:start-plan` は設計書から実装戦略を策定し、タスクを抽出して計画書を作成するオーケストレータスキル。
文書取得 → 実装戦略策定 → タスク抽出・分割 → 計画書作成 → AIレビュー → 人間承認の流れで動作する。

### Agent への委譲 DLID-97wpyk7t2vmk

以下の工程を委譲する（DLID-z95x19p40s6p）:

| 工程           | Agent                                                                               |
| -------------- | ----------------------------------------------------------------------------------- |
| 実装戦略の策定 | カスタム Agent `forge:plan-strategist`（役割・制約・手順・出力を 1 ファイルで持つ） |
| AIレビュー     | `/forge:review`                                                                     |

要件定義書・設計書・ルールの収集は Agent に委譲せず、オーケストレータが検索スキルを直接呼ぶ（[DES-010][des-010] §3.1）。

実装戦略の策定をカスタム Agent とするのは、手順と制約を Agent の定義に固定するためである。

この Agent は、依頼に挙がった要件定義書・設計書に加えて、**関連する既存の仕様書と既存コードを読む**。既存の仕様とコードを読まなければ戦略は立てられないためである。関連する既存の仕様書の検索は Agent が行わず、オーケストレータが Phase 2 で行って依頼に載せる。検索の途中で利用者への確認（索引の更新など）が要ることがあり、Agent の中からは確認を出せないためである（[DES-010][des-010] §3.1）。

差分開発で既存実装と旧仕様を読むが、実装期間中は旧仕様を書き換えてはならない（[additive_development_spec.md][additive-development-spec] §3）。Agent が書いてよいのは依頼が指す戦略書 1 ファイルだけであり、仕様書・コードの書き換えは制約として禁じる。

### Agent との受け渡し DLID-mzg8wps2vabt

一過性の依頼と終了の値は識別値を介して受け渡す（DLID-1t4eyat3jpvp）。受け渡しは [forge_agent_data_exchange_rules.md][forge-agent-data-exchange-rules] に従う。戦略書は大きくなりうるため、依頼の中身も戦略書の本文も prompt / return value に載せない。

| 本書が決める事項 | 内容                                                                                                                                                                                                                                 |
| ---------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| 識別値           | `output_dir`（計画書と同じディレクトリ）と `feature` の 2 つ。feature ディレクトリで分離されているため、実行ごとの識別子は持たない                                                                                                   |
| 置き場           | `output_dir`。計画書・`tasks/` と同じ場所                                                                                                                                                                                            |
| 依頼             | `{feature}_strategy_request.json`。フィールドは `feature` / `requirement_docs`（0 件以上）/ `design_docs`（1 件以上）/ `rules_docs` / `related_spec_docs`（0 件以上）/ `existing_strategy` / `strategy_path`（パスはすべて絶対パス） |
| 結果             | 戦略書 `{feature}_strategy.md`（Agent が直接書く）と、終了の値 `{feature}_strategy_result.json`                                                                                                                                      |
| エラー値         | 持たない（空集合）。渡された文書が読めないのは収集直後の状態ではバグか障害が原因であり、原因ごとの値は作らない。関連仕様や既存実装が見つからないのは戦略書に明記して続ける判定事項である                                             |
| 片付け           | 成否にかかわらず依頼と終了の値の記録を削除する。戦略書は計画書と同じライフサイクルで残す                                                                                                                                             |

script は `plugins/forge/scripts/plan/strategy_exchange.py` の 1 本で、4 つのサブコマンドを持つ。本スキルと Agent の双方が呼ぶため、スキルの内側ではなく共有 script の置き場に置く。

| サブコマンド   | 呼ぶ主体        | 動作                                                                                 |
| -------------- | --------------- | ------------------------------------------------------------------------------------ |
| `open`         | start-plan      | 依頼を組み立てて公開する。既存戦略書の有無を判定して依頼に入れ、前回の終了の値を消す |
| `request-path` | plan-strategist | 公開済みの依頼の絶対パスだけを返す                                                   |
| `finish`       | plan-strategist | 戦略書が書かれていることを確かめ、終了の値 `"0"` を記録する。上書きしない            |
| `check`        | start-plan      | 終了の値が `"0"` なら戦略書のパスを返す。成否にかかわらず依頼と記録を削除する        |

---

## 2. フローチャート DLID-yk1afykxtqtw

```mermaid
flowchart TD
    User([ユーザー]) --> ORCHESTRATOR["start-plan orchestrator"]

    ORCHESTRATOR --> PREREQ["前提確認<br>.doc_structure.yaml<br>Feature名<br>モード判定"]

    PREREQ --> CONTEXT

    subgraph CONTEXT["Phase 1: コンテキスト収集"]
        A1["仕様書の検索"] --> RV_SPECS["検索結果<br>（仕様書）"]
        A2["ルールの検索"] --> RV_RULES["検索結果<br>（計画書ルール）"]
    end

    CONTEXT --> READ["Phase 2: 文書読み込み<br>追加開発かどうかの判定<br>関連する既存の仕様書の検索"]

    READ --> STRATEGY_PHASE

    subgraph STRATEGY_PHASE["Phase 3: 実装戦略策定"]
        OPEN["依頼を置く<br>strategy_exchange open"] --> SA["forge:plan-strategist<br>戦略書を直接書く"]
        SA --> CHECK["成否の判定<br>strategy_exchange check"]
        CHECK -->|"成功"| APPROVAL{"ユーザー承認?"}
        CHECK -->|"失敗・再実行"| OPEN
        CHECK -->|"失敗・中止"| ABORT([中止])
        APPROVAL -->|"修正要望"| FIX["呼び出し元が戦略書を直接修正"]
        FIX --> APPROVAL
    end

    APPROVAL -->|"承認"| MODE_CHECK{モード?}

    MODE_CHECK -->|"新規作成"| CREATE
    MODE_CHECK -->|"更新"| UPDATE_CHECK

    UPDATE_CHECK["既存計画書の確認"] --> CREATE

    CREATE["Phase 4: 計画書作成<br>戦略に基づくタスク抽出"] --> QA["完全性チェック"]

    QA --> AI_REVIEW["Phase 5: AIレビュー<br>review --files {作成ファイル} --auto"]

    AI_REVIEW --> TOC["forge:update-db-specs"]

    TOC --> COMMIT["anvil:commit"]

    COMMIT --> DONE([完了])
```

---

## 3. フェーズ詳細 DLID-ak08wk3hkraz

### 前提確認フェーズ [MANDATORY] DLID-x1errzwrs1rq

| Step | 内容                                                           | 実行者       |
| ---- | -------------------------------------------------------------- | ------------ |
| 1    | `.doc_structure.yaml` の確認                                   | orchestrator |
| 2    | Feature 名の確定（引数 or AskUserQuestion。DLID-tadfv5fhkz3d） | orchestrator |
| 3    | モード判定（新規作成 / 更新）                                  | orchestrator |
| 4    | defaults 読み込み                                              | orchestrator |

**読み込む defaults:**

- [plan_principles_spec.md][plan-principles-spec] — 計画書作成原則ガイド

### Phase 1: コンテキスト収集 [MANDATORY] DLID-hj1350cj4mab

| 収集対象            | 手段                    | 出力                                 |
| ------------------- | ----------------------- | ------------------------------------ |
| 要件定義書 + 設計書 | `/forge:query-db-specs` | 検索結果（仕様書のパスの一覧）       |
| 実装ルール          | `/forge:query-db-rules` | 検索結果（計画書ルールのパスの一覧） |

**設計書は必須入力。** 実装戦略の前提であり、見つからない場合は AskUserQuestion でユーザーにパスを手動指定してもらう。指定できなければ中止する。**要件定義書は任意**（要件定義書を持たないプロジェクトがある）。

### Phase 2: 文書の読み込み DLID-6haar131n8qv

| Step | 内容                                                                                                                                                                                                                         | 実行者       |
| ---- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------ |
| 2.1  | 仕様書の検索結果 → 要件定義書・設計書を Read（設計書が無ければ利用者に手動指定してもらう。指定できなければ中止）。計画書ルールの検索結果 → プロジェクト固有ルールを Read                                                     | orchestrator |
| 2.2  | 読み込んだ設計書・要件定義書の一時マーカー（`feature_type: temporary-feature`）を `feature_marker.py` で判定する。追加開発なら、追加開発の規範文書を Read する。引数では指定しない                                           | orchestrator |
| 2.3  | `/forge:query-db-specs` で、関連する既存の仕様書（追加開発では旧仕様、型を問わず依存・接続する機能の仕様）を検索する。当該 feature の文書は除く。失敗時・検索が行われなかったときは後続へ進まない（[DES-010][des-010] §3.5） | orchestrator |

### Phase 3: 実装戦略の策定 [MANDATORY] DLID-dnrsdv26yzjb

| Step | 内容                                                                                                                                  | 実行者                |
| ---- | ------------------------------------------------------------------------------------------------------------------------------------- | --------------------- |
| 3.1  | `strategy_exchange open` で依頼を置く（要件定義書・設計書・ルール文書・関連する既存の仕様書のパス。既存戦略書の有無は script が判定） | orchestrator          |
| 3.2  | `forge:plan-strategist` を識別値（`output_dir` / `feature`）だけで起動する                                                            | forge:plan-strategist |
| 3.3  | `strategy_exchange check` で成否を判定する                                                                                            | orchestrator          |
| 3.4  | 戦略書のパスを提示し、ユーザー承認を取得する。修正要望は orchestrator が直接直す（Agent が書くのは 1 回だけ）                         | orchestrator          |

**入力**: Phase 2 で確定した設計書パス（1 件以上）・要件定義書パス（あれば）+ 計画書ルールの検索結果のルール文書パス + Phase 2 で検索した関連する既存の仕様書のパス
**出力**: `{output_dir}/{feature}_strategy.md`（Agent が直接書く）。orchestrator が受け取るのは成否と戦略書のパスだけ

差分開発型（要件定義書・設計書が `feature_type: temporary-feature` を持つ）の場合、戦略書は既存実装と新仕様の不一致と、各々への処置（修正 / 削除 / 新規作成 / 統合 / 分割）を含む。要件定義書を入力に含めるのは、差分開発型かどうかの判定と新旧の突き合わせに要るためである。

### Phase 4: 計画書の作成・更新 DLID-9gebcqqx39a4

| Step | 内容                                                                                                                                                                                                          |
| ---- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 4.1  | 更新モード時: 既存計画書の確認（要件・設計反映状況、未着手タスク把握）                                                                                                                                        |
| 4.2  | 実装戦略のフェーズ分割に基づきタスク抽出・分割                                                                                                                                                                |
| 4.3  | 候補 JSON を組み立て、識別子を解決し、漏れを確かめてから、`write_plan.py` へ渡して計画書へ書き出す（DLID-47mx8a943xcd、DLID-8qjc3qxbgw1e）。構造とタスク ID の一意性は script が検査する（DLID-nm82ax96h21w） |
| 4.4  | 完全性チェック [MANDATORY]                                                                                                                                                                                    |

各タスクの `required_files` には `{feature}_strategy.md` を必ず含める（戦略書は索引の対象外で、文書の識別子を持たない）。executor が単一タスクだけを実装する場合でも、全体戦略・フェーズ意図・リスク対策を理解したうえで実装判断できるようにする。

入力の設計書・要件定義書の冒頭に用語集の ID があれば、その用語集の文書の識別子も、すべてのタスクの `required_documents` に含める。executor が、`[用語]` と書かれた語を日常の意味で読まないようにするためである。索引されない戦略書はパス、索引される用語集は識別子で指す（DLID-kzaq593wnrbw）。

**タスク粒度 [MANDATORY]:**

- 1 Agent が単独で実行・完結できる単位
- 5〜10 項目程度
- ビルド成功（コンパイル通過）が完了条件

**完全性チェック項目:**

- 実装戦略のフェーズ分割がタスク優先度に反映されているか
- 要件漏れ・設計漏れの候補をすべて確かめ、計画漏れが無く、実装で実現する節がタスクに受けられていること（4.3 で求めた結果）
- 優先度と依存関係の整合性（DLID-nm82ax96h21w）

### Phase 5: AIレビュー DLID-fpja9extqv6d

| Step | 内容                                                               | 実行者              |
| ---- | ------------------------------------------------------------------ | ------------------- |
| 5.1  | `/forge:review --files {作成ファイル} --auto` 実行（差分のみ対象） | review ワークフロー |

### 完了処理 DLID-xmhexjqw18ha

AI レビューの後、次の順で進める（DLID-cebcwgcfajye）。

| Step | 内容                                    |
| ---- | --------------------------------------- |
| 6.1  | `/forge:update-db-specs` 実行           |
| 6.2  | `/anvil:commit` による commit/push 確認 |

---

## 4. 設計原則 DLID-bzn0chka2s5q

### タスクは Agent 実行単位で分割 [MANDATORY] DLID-6p5tttv2ejmx

1つのタスクは 1 Agent が単独で実行・完結できる粒度とする（DLID-scen8h18by0s）。
タスク完了条件は「ビルド成功（コンパイル通過）」を最低基準とする。

### トレーサビリティの確保 DLID-n1z5h3gz1z56

計画書には対応表を持たせない。各タスクが実現する設計の節を `design_section_ids` で指し、要件と設計の対応は設計書に直書きした要件の節の識別子が持つ（DLID-psw6bs9prnas）。

- 書き出す前に、`design_section_ids` と `required_documents` の識別子を `/forge:resolve-db-ids` で解決し、種類（設計書の節か、文書か）を確かめる
- 書き出す前に、漏れを `trace_links.py` で求める（[DES-074][des-074]「漏れの検出」）。設計漏れの候補は AI が確かめ、実装で実現する節はタスクを足して解消し、タスクが実現するものではない節（基本設計の全体像など）は根拠を添えて報告する。計画漏れは候補ではなく、タスクを足して必ず解消する。要件漏れと要件の無い設計の候補は AI が確かめ、本物があれば設計に戻すため利用者へ報告して止まる

### 更新モードの既存資産確認 DLID-mv6wm17gsrvy

更新時は既存計画書を Read し、以下を把握してから更新する:

- 要件定義書・設計書への反映状況
- 未着手タスクの有無
- 完了済みタスクとの整合性

---

## 5. 次ステップの案内 DLID-5w7dw564h4ar

```
/forge:start-implement {feature}    # タスクの実行を開始
```

---

## 6. 関連ファイル DLID-n1396f9y4n1k

| ファイル                                                                            | 説明                                        |
| ----------------------------------------------------------------------------------- | ------------------------------------------- |
| [start-plan SKILL.md][start-plan-skill]                                             | スキル仕様                                  |
| [plan-strategist.md][plan-strategist]                                               | 実装戦略 Agent の役割・制約・策定手順・出力 |
| [strategy_exchange.py](../../../../plugins/forge/scripts/plan/strategy_exchange.py) | 実装戦略の依頼と終了の値の受け渡し          |
| [strategy_principles_spec.md][strategy-principles-spec]                             | 実装戦略書の定義と原則                      |
| [DES-074][des-074]                                                                  | 計画書の形式と要件・設計・計画の漏れ検査    |
| [plan_principles_spec.md][plan-principles-spec]                                     | 計画書作成原則ガイド                        |

[des-010]: DES-010_create_skills_orchestrator_design.md "4e195f68f013 DLID-s1ds8dcyfn7p"
[additive-development-spec]: ../../../../plugins/forge/docs/additive_development_spec.md "edc308b70e79 DLID-cyrk9xr8vcap"
[forge-agent-data-exchange-rules]: ../../../rules/forge_agent_data_exchange_rules.md "d359747d755f DLID-7zh3q09p2acs"
[plan-principles-spec]: ../../../../plugins/forge/docs/plan_principles_spec.md "3eef41786de3 DLID-t8jcg5jkb5mj"
[start-plan-skill]: ../../../../plugins/forge/skills/start-plan/SKILL.md
[plan-strategist]: ../../../../plugins/forge/agents/plan-strategist.md
[strategy-principles-spec]: ../../../../plugins/forge/docs/strategy_principles_spec.md "83877aa6a3b5 DLID-540ak6kxrsxp"
[des-074]: DES-074_plan_format_design.md "bb0debc5e106 DLID-42wh7646hjhq"
