---
doc_link_id: DLID-1585cw3yt8pa
---

# DES-019 forge 計画書作成ワークフロー 設計書 DLID-5jfwvf0xktz2

## 1. 概要 DLID-10n4ke3bkt22

`/forge:start-plan` は設計書から実装戦略を策定し、タスクを抽出して計画書を作成するオーケストレータスキル。
文書取得 → 実装戦略策定 → タスク抽出・分割 → 計画書作成 → AIレビュー → 人間承認の流れで動作する。

### 委譲 DLID-97wpyk7t2vmk

<!-- satisfies: DLID-z95x19p40s6p(054c07) DLID-cf9v4hahqs5p(79593b) -->

以下の工程を委譲する:

| 工程       | 委譲先          |
| ---------- | --------------- |
| AIレビュー | `/forge:review` |

要件定義書・設計書・ルールの収集は Agent に委譲せず、オーケストレータが検索スキルを直接呼ぶ（[DES-010 概要][DLID-8k06jb24sm0m]）。

**実装戦略の策定は委譲しない。オーケストレータが自分で行う**。戦略書は、策定の後、同じオーケストレータが利用者の承認にかけ、タスクへ分解する。策定を別の Agent に委ねると、オーケストレータは、戦略の根拠（読んだ文書とコード、気づいた食い違い）を持たないまま、戦略書を直し、承認を求め、タスクを作ることになる。

オーケストレータは、要件定義書・設計書に加えて、**関連する既存の仕様書と既存コードを読む**。既存の仕様とコードを読まなければ戦略は立てられないためである。策定の手順と戦略書の構成は、[実装戦略書の策定手順][strategy-method] が持つ。

差分開発で既存実装と旧仕様を読むが、実装期間中は旧仕様を書き換えてはならない（[additive_development_spec.md 書き換えないもの][DLID-hx0y9yd753zt]）。策定で書いてよいのは戦略書 1 ファイルだけである。

設計書・要件定義書の誤りや矛盾、設計書の記述と戦略の処置の食い違いに気づいたときは、解釈を戦略書に書いて進めず、策定を止めて利用者へ報告する。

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

    CONTEXT --> READ["Phase 2: 文書読み込み<br>追加開発かどうかの判定<br>関連する既存の仕様書の検索<br>設計の見直しの確認"]

    READ --> STRATEGY_PHASE

    subgraph STRATEGY_PHASE["Phase 3: 実装戦略策定"]
        METHOD["策定の手順を読む"] --> SA["orchestrator が策定し<br>戦略書を書く"]
        SA -->|"設計の誤り・矛盾に気づいた"| STOP([止めて利用者へ報告])
        SA --> CHECK["調査の記録を確かめる<br>check_strategy_survey"]
        CHECK -->|"記録が欠けている"| SA
        CHECK -->|"欠けなし"| APPROVAL{"ユーザー承認?"}
        APPROVAL -->|"修正要望"| FIX["orchestrator が戦略書を修正し<br>変更点を示す"]
        FIX --> CHECK
    end

    APPROVAL -->|"承認"| MODE_CHECK{モード?}

    MODE_CHECK -->|"新規作成"| CREATE
    MODE_CHECK -->|"更新"| UPDATE_CHECK

    UPDATE_CHECK["既存計画書の確認"] --> CREATE

    CREATE["Phase 4: 計画書作成<br>戦略に基づくタスク抽出"] --> SPLIT_APPROVAL{"タスクの分け方を<br>ユーザー承認?"}
    SPLIT_APPROVAL -->|"修正要望"| CREATE
    SPLIT_APPROVAL -->|"承認"| WRITE["候補 JSON の組み立て<br>漏れの確認"]
    WRITE -->|"分け方が変わった"| SPLIT_APPROVAL
    WRITE -->|"変わらない"| PLAN["write_plan が計画書を書く"]
    PLAN --> QA["完全性チェック"]

    QA --> AI_REVIEW["Phase 5: AIレビュー<br>review --target {作成ファイル} --auto"]

    AI_REVIEW --> TOC["forge:update-db-specs"]

    TOC --> COMMIT["anvil:commit"]

    COMMIT --> DONE([完了])
```

---

## 3. フェーズ詳細 DLID-ak08wk3hkraz

### 前提確認フェーズ [MANDATORY] DLID-x1errzwrs1rq

<!-- satisfies: DLID-tadfv5fhkz3d(c7e9b3) -->

| Step | 内容                                        | 実行者       |
| ---- | ------------------------------------------- | ------------ |
| 1    | `.doc_structure.yaml` の確認                | orchestrator |
| 2    | Feature 名の確定（引数 or AskUserQuestion） | orchestrator |
| 3    | モード判定（新規作成 / 更新）               | orchestrator |
| 4    | defaults 読み込み                           | orchestrator |

**読み込む defaults:**

- [plan_principles_spec.md][plan-principles-spec] — 計画書作成原則ガイド

### Phase 1: コンテキスト収集 [MANDATORY] DLID-hj1350cj4mab

<!-- satisfies: DLID-z95x19p40s6p(054c07) -->

| 収集対象            | 手段                    | 出力                                   |
| ------------------- | ----------------------- | -------------------------------------- |
| 要件定義書 + 設計書 | `/forge:query-db-specs` | 検索結果（仕様書の DLID の一覧）       |
| 実装ルール          | `/forge:query-db-rules` | 検索結果（計画書ルールの DLID の一覧） |

**設計書は必須入力。** 実装戦略の前提であり、見つからない場合は AskUserQuestion でユーザーにパスを手動指定してもらう。指定できなければ中止する。**要件定義書は任意**（要件定義書を持たないプロジェクトがある）。

### Phase 2: 文書の読み込み DLID-6haar131n8qv

<!-- satisfies: DLID-z95x19p40s6p(054c07) -->

| Step | 内容                                                                                                                                                                                                                                                                                                                           | 実行者       |
| ---- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------ |
| 2.1  | 検索結果の DLID の位置（文書のパスと行の範囲）を `doc-link:read-sections --paths-only` で得て読む。仕様書の検索結果 → 当該 feature の要件定義書・設計書は文書 ID で解決し、全文を Read（設計書が無ければ利用者に手動指定してもらう。指定できなければ中止）。計画書ルールの検索結果 → プロジェクト固有ルールを Read             | orchestrator |
| 2.2  | 読み込んだ設計書・要件定義書の一時マーカー（`feature_type: temporary-feature`）を `feature_marker.py` で判定する。追加開発なら、追加開発の規範文書を Read する。引数では指定しない                                                                                                                                             | orchestrator |
| 2.3  | `/forge:query-db-specs` で、関連する既存の仕様書（追加開発では旧仕様、型を問わず依存・接続する機能の仕様）を検索する。当該 feature の文書は除く。返ったセクションを読み、関連するかもしれないと返された文書は読んで要否を決める。失敗時・検索が行われなかったときは後続へ進まない（[DES-010 失敗時の扱い][DLID-ecx9m53ymvs3]） | orchestrator |
| 2.4  | 計画の元になる設計が、今の要件を満たすと確かめられているかを `trace_links.py` で調べる。移行が要る設計書と見直す対応がどちらも無くなるまで、Phase 3 へ進まない（[DES-102 見直しを示す場面][dl-qgjtva]）                                                                                                                        | orchestrator |

### Phase 3: 実装戦略の策定 [MANDATORY] DLID-dnrsdv26yzjb

<!-- satisfies: DLID-cf9v4hahqs5p(79593b) -->

| Step | 内容                                                                                                                   | 実行者       |
| ---- | ---------------------------------------------------------------------------------------------------------------------- | ------------ |
| 3.1  | 策定の手順（[実装戦略書の策定手順][strategy-method]）を読む                                                            | orchestrator |
| 3.2  | 手順に従って策定し、戦略書を書く。既存の戦略書があれば土台にする。設計の誤り・矛盾に気づいたら、止めて利用者へ報告する | orchestrator |
| 3.3  | `check_strategy_survey.py` で、戦略書の「調査した範囲」が入力のすべての文書と逆引きを記録しているかを確かめる          | orchestrator |
| 3.4  | 戦略書のパスを提示し、ユーザー承認を取得する。修正要望は orchestrator が直し、変更点を示して、3.3 をやり直す           | orchestrator |

**入力**: Phase 2 で確定した設計書パス（1 件以上）・要件定義書パス（あれば）+ 計画書ルールの検索結果のルール文書パス + Phase 2 で検索した関連する既存の仕様書のパス
**出力**: `{output_dir}/{feature}_strategy.md`（orchestrator が書く）

戦略書の判断基準は [実装戦略の原則][strategy-principles-spec] に、策定の手順と構成は [実装戦略書の策定手順][strategy-method] に従う。

調査の記録の検査は `plugins/forge/scripts/plan/check_strategy_survey.py` が行う。戦略書のパスと、入力の文書のパスを受け取り、「調査した範囲」の節に、各文書のファイル名と状態（読んだ / 読めなかった）を持つ行と、逆引きの行があるかを見る。読んだことの証明ではなく、記録の欠け（読み飛ばし）を機械的に見つけるためのものである。欠けが見つかっても、検査は完了しているので終了コードは 0 で、結果は `complete` と `missing` が持つ（[script のエラー出力][plugin-script-error-output-rules]）。何も書き込まない。

型を問わず、戦略書は、実現することごとの既存の実装の扱い（使う / 直す / 置き換える / 新しく作る）を持つ。新しく作るものには、同じ役割の実装を探した語・範囲・結果を書く。同じ役割のものを並べて作ることを、計画の前に防ぐためである。

差分開発型（要件定義書・設計書が `feature_type: temporary-feature` を持つ）の場合、戦略書は既存実装と新仕様の不一致と、各々への処置（修正 / 削除 / 新規作成 / 統合 / 分割）を含む。要件定義書を入力に含めるのは、差分開発型かどうかの判定と新旧の突き合わせに要るためである。

### Phase 4: 計画書の作成・更新 DLID-9gebcqqx39a4

<!-- satisfies: DLID-47mx8a943xcd(decc9d) DLID-8qjc3qxbgw1e(229691) DLID-nm82ax96h21w(10d50b) DLID-kzaq593wnrbw(841227) dl-z1nadh(603ddd) DLID-scen8h18by0s(45bda9) DLID-0k4wtqqzmj04(f14687) DLID-xbe5cg11v3b0(2246da) DLID-psw6bs9prnas(73dc37) -->

| Step | 内容                                                                                                                                             |
| ---- | ------------------------------------------------------------------------------------------------------------------------------------------------ |
| 4.1  | 更新モード時: 既存計画書の確認（要件・設計反映状況、未着手タスク把握）                                                                           |
| 4.2  | 実装戦略のフェーズ分割に基づき、目的が共通するまとまりでタスクを抽出し、タスクの分け方の承認を得る                                               |
| 4.3  | 候補 JSON を組み立て、識別子を解決し、漏れを確かめてから、`write_plan.py` へ渡して計画書へ書き出す。構造とタスク ID の一意性は script が検査する |
| 4.4  | 完全性チェック [MANDATORY]                                                                                                                       |

各タスクの `required_files` には `{feature}_strategy.md` を必ず含める（戦略書は索引の対象外で、文書の識別子を持たない）。executor が単一タスクだけを実装する場合でも、全体戦略・フェーズ意図・リスク対策を理解したうえで実装判断できるようにする。

入力の設計書・要件定義書の冒頭に用語集の ID があれば、その用語集の文書の識別子も、すべてのタスクの `required_documents` に含める。executor が、`[用語]` と書かれた語を日常の意味で読まないようにするためである。索引されない戦略書はパス、索引される用語集は識別子で指す。

**タスクの分け方の承認**: 4.2 の終わりに、フェーズごとのタスク・タスクグループ・分けた理由と、タスクの数、executor の起動数の見込みを示し、AskUserQuestion で承認を得る。候補 JSON を組み立てる前に置くのは、説明や受け入れ基準を書いた後に分け方が変わると、書き直しになるためである。

- executor の起動数の見込みは、完了していないタスクの数と同じである。`/forge:start-implement` は 1 タスクにつき executor を 1 回起動し、レビューのための Agent を起動しない。再実行の分は予測できないので、含めないことを添える
- 4.3 の漏れの確認でタスクが足されるなど、承認の後に分け方が変わったときは、`write_plan.py` を呼ぶ前に、変わった点を示して承認を得直す

**タスク粒度 [MANDATORY]:**

- 1 Agent が単独で実行・完結できる単位。これが大きさの上限である
- 目的が共通する作業は、タスクグループにまとめる。途中のタスクの完了時点でビルド・テストが通ることだけを理由に、独立したタスクに分けない
- 大きさは、やるべき内容の項目数（5〜10 項目程度が目安）だけでなく、受け入れ基準の数と、変更するファイルの数も合わせて見る
- ビルド成功（コンパイル通過）が完了条件。確認するのは、タスクグループ（グループに属さないタスクでは、そのタスク）の完了時点である。タスクグループの途中のタスクはビルドが通らなくてよい

**完全性チェック項目:**

- 実装戦略のフェーズ分割がタスク優先度に反映されているか
- 要件漏れ・設計漏れの候補をすべて確かめ、計画漏れが無く、実装で実現する節がタスクに受けられていること（4.3 で求めた結果）
- 優先度と依存関係の整合性

### Phase 5: AIレビュー DLID-fpja9extqv6d

<!-- satisfies: DLID-cebcwgcfajye(c931e2) -->

| Step | 内容                                                                | 実行者              |
| ---- | ------------------------------------------------------------------- | ------------------- |
| 5.1  | `/forge:review --target {作成ファイル} --auto` 実行（差分のみ対象） | review ワークフロー |

### 完了処理 DLID-xmhexjqw18ha

<!-- satisfies: DLID-cebcwgcfajye(c931e2) -->

AI レビューの後、次の順で進める。

| Step | 内容                                    |
| ---- | --------------------------------------- |
| 6.1  | `/forge:update-db-specs` 実行           |
| 6.2  | `/anvil:commit` による commit/push 確認 |

---

## 4. 設計原則 DLID-bzn0chka2s5q

### タスクは Agent 実行単位で分割 [MANDATORY] DLID-6p5tttv2ejmx

<!-- satisfies: DLID-scen8h18by0s(45bda9) DLID-xbe5cg11v3b0(2246da) -->

1つのタスクは 1 Agent が単独で実行・完結できる粒度とする。
タスク完了条件は「ビルド成功（コンパイル通過）」を最低基準とする。ただし、タスクグループの途中のタスクは対象外で、グループの最後のタスクの完了時点で確認する（`build_check` を、途中のタスクは `skip`、最後のタスクは `on_group_complete` とする）。

### トレーサビリティの確保 DLID-n1z5h3gz1z56

<!-- satisfies: DLID-psw6bs9prnas(73dc37) -->

計画書には対応表を持たせない。各タスクが実現する設計の節を `design_section_ids` で指し、要件と設計の対応は設計書の充足の宣言が持つ。

- 書き出す前に、`design_section_ids` と `required_documents` の識別子の位置を `doc-link:read-sections --paths-only` で得て、種類（設計書の節か、文書か）を確かめる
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

[plugin-script-error-output-rules]: ../../../rules/plugin_script_error_output_rules.md "f1c5b6752ce7 DLID-fz66nns8q521"
[strategy-method]: ../../../../plugins/forge/docs/strategy_method.md "a58fdd91b1dc dl-2fe99w"
[plan-principles-spec]: ../../../../plugins/forge/docs/plan_principles_spec.md "0b5aae5b57ed DLID-t8jcg5jkb5mj"
[strategy-principles-spec]: ../../../../plugins/forge/docs/strategy_principles_spec.md "59c627bfbc25 DLID-540ak6kxrsxp"
[des-074]: DES-074_plan_format_design.md "dbdc7d0b6c0d DLID-42wh7646hjhq"
[DLID-8k06jb24sm0m]: DES-010_create_skills_orchestrator_design.md#31-概要-dlid-8k06jb24sm0m "15ea1ef421b0 DLID-8k06jb24sm0m"
[DLID-hx0y9yd753zt]: ../../../../plugins/forge/docs/additive_development_spec.md#3-実装期間中に書き換えないもの-dlid-hx0y9yd753zt "5750cbe3b027 DLID-hx0y9yd753zt"
[DLID-ecx9m53ymvs3]: DES-010_create_skills_orchestrator_design.md#35-失敗時の扱いと表示-dlid-ecx9m53ymvs3 "569315f27b07 DLID-ecx9m53ymvs3"
[dl-qgjtva]: ../../doc-link-dlid/design/DES-102_dlid_operation_design.md#見直しを示す場面 "0cd94767dc21 dl-qgjtva"
