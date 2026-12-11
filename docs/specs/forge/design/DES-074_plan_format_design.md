---
doc_link_id: DLID-42wh7646hjhq
---

# 計画書 デフォルトフォーマット DLID-89nwcbbnh6wz

プロジェクト固有の `plan_format.md` が見つからない場合に使用する汎用フォーマット。

作成原則: [plan_principles_spec.md][plan-principles-spec]

本文書は、計画書の形式と、複数のスキルが共有する `feature_marker.py` の並行状態判定の契約・`add_feature_marker.py` の一時マーカーの書き込みの契約を定義する開発文書である（配布物ではない）。AI はランタイムでこの文書を読まない。計画書を消費する `start-implement` の script の契約は、[DES-088][des-088] が定める。

要件: [REQ-024 実装計画書 要件定義書][req-024]

## フォーマット選定理由 DLID-24jey4ez4zdd

計画書は JSON を使用する。理由:

- タスクID・優先度・依存関係・ステータス等、全てが構造化データ
- `start-implement` が機械的にパース・更新する必要がある（タスク選択・依存チェック・完了更新）
- Markdown テーブルは AI によるパースが不確実（列幅崩れ・`<br>` 改行等）
- 生成・読取・検証を script（標準ライブラリ `json`）に一元化することで、AI がファイル形式を意識する必要をなくす

要件定義書・設計書は mermaid や自由記述を含むため Markdown を維持する。

---

## 追加 feature の計画書（frontmatter を付与しない） DLID-bj51jfdsfh51

計画書には frontmatter を付与しない。追加 feature に属する計画書かどうかは、`requirements_traceability` が参照する要件定義書、または `design_traceability` が参照する設計書の、いずれかの `feature_type: temporary-feature` frontmatter を辿って判定する。計画書自体に重複してマーカーを持たせる必要はない。

トップレベルキーは `requirements_traceability` / `design_traceability` / `tasks` のみ許容する（それ以外の追加は 🟡 major 違反）。

判定基準・旧仕様の置き換え・merge 手順: [additive_development_spec.md][additive-development-spec] §1 適用条件

---

## JSON スキーマ DLID-wpnav2v7qbqd

ファイル名: `{feature}_plan.json`

```json
{
  "requirements_traceability": [
    {
      "requirement_id": "dl-a1b2c3",
      "label": "REQ-001 FNC-001",
      "title": "要件のタイトル",
      "design_id": "DES-001",
      "status": "pending"
    }
  ],
  "design_traceability": [
    {
      "design_id": "DES-001",
      "title": "設計書のタイトル",
      "requirement_ids": ["dl-a1b2c3"],
      "task_ids": ["TASK-001", "TASK-002"]
    }
  ],
  "tasks": [
    {
      "task_id": "TASK-001",
      "title": "タスクのタイトル",
      "priority": 90,
      "status": "pending",
      "design_id": "DES-001",
      "depends_on": [],
      "group_id": null,
      "build_check": "per_task",
      "description": ["やるべきこと 1", "やるべきこと 2", "やるべきこと 3"],
      "acceptance_criteria": "受け入れ基準の記述",
      "required_reading": ["path/to/design.md", "path/to/rule.md"]
    }
  ]
}
```

---

## フィールド定義 DLID-azv7wrdbxj39

### requirements_traceability DLID-c0a320cz03de

| フィールド     | 型     | 必須 | 説明                                                                                                                                 |
| -------------- | ------ | ---- | ------------------------------------------------------------------------------------------------------------------------------------ |
| requirement_id | string | Yes  | 要件の単位（要件の見出しの節。要件が 1 件だけの要件定義書は文書）の、文書検索のための識別子。文書 ID・要件 ID は重複するため使わない |
| label          | string | Yes  | 人が読む要件の名前（例: `REQ-001 FNC-001`）。報告に使い、照合には使わない                                                            |
| title          | string | Yes  | 要件のタイトル                                                                                                                       |
| design_id      | string | Yes  | 対応する設計ID                                                                                                                       |
| status         | enum   | Yes  | `pending` / `completed`                                                                                                              |

### design_traceability DLID-zfmpsg19gvba

| フィールド      | 型       | 必須 | 説明                                                    |
| --------------- | -------- | ---- | ------------------------------------------------------- |
| design_id       | string   | Yes  | 設計ID                                                  |
| title           | string   | Yes  | 設計書のタイトル                                        |
| requirement_ids | string[] | Yes  | 対応する要件の識別子（`requirement_id` と同じ値）の配列 |
| task_ids        | string[] | Yes  | 対応するタスクID の配列                                 |

### tasks DLID-90ptpxe2910n

| フィールド          | 型          | 必須 | 説明                                                                                                                |
| ------------------- | ----------- | ---- | ------------------------------------------------------------------------------------------------------------------- |
| task_id             | string      | Yes  | タスクID（`TASK-001` 形式）。計画書内で一意。空文字列・空白のみは不可                                               |
| title               | string      | Yes  | タスクのタイトル                                                                                                    |
| priority            | integer     | Yes  | 優先度 1-99                                                                                                         |
| status              | enum        | Yes  | `pending` / `in_progress` / `implemented` / `completed` / `failed`                                                  |
| design_id           | string/null | Yes  | 対応する設計ID。なければ `null`                                                                                     |
| depends_on          | string[]    | Yes  | 依存するタスクID の配列。なければ `[]`                                                                              |
| group_id            | string/null | Yes  | タスクグループの ID と通し番号（`GROUP-001 (1/3)`）。独立したタスクは `null`                                        |
| build_check         | enum        | Yes  | `per_task`（完了時にビルドを確認）/ `skip`（確認しない）/ `on_group_complete`（タスクグループの最後のタスクで確認） |
| description         | string[]    | Yes  | やるべき内容の配列（1項目 = 1行）                                                                                   |
| acceptance_criteria | string/null | Yes  | 受け入れ基準。なければ `null`                                                                                       |
| required_reading    | string[]    | Yes  | 必読文書パスの配列。なければ `[]`                                                                                   |

---

## status の遷移 DLID-42csqzcr792e

`status` の値は、上の表のとおりである。各値の意味は [REQ-024][req-024] FNC-002 が、許される遷移と失敗の波及は [DES-088][des-088] 6.3 が定める。

---

## 優先度の目安 DLID-h1xnfsnj4tvj

| 範囲  | 意味                                               |
| ----- | -------------------------------------------------- |
| 70-99 | 高: コアビジネスロジック・共通基盤・ブロッカー解消 |
| 40-69 | 中: 主要機能                                       |
| 1-39  | 低: UI・補助機能                                   |

---

## `feature_marker.py` の並行状態判定の契約 DLID-59s7z6h118sr

要件: [REQ-025 差分開発の仕組み 要件定義書][req-025] FNC-003（仕様の適用者への伝達）・FNC-005（識別できない場合の扱い）

### frontmatter の解析 DLID-5yq8gcm2pq9m

文書先頭の YAML frontmatter（`---` で囲まれたブロック）から `feature_type` の値を取り出す。標準ライブラリのみで実装する（PyYAML 禁止）。この解析は複数の SKILL が再利用する汎用処理のため、共有低レベル script（`plugins/forge/scripts/doc_structure/feature_marker.py`）に置く。`/forge:start-implement` は、必読文書とレビューの規範のうち並行状態にある文書を求めるために、`/forge:start-design` は、入力の要件定義書の一時マーカーの有無を判定するために、同じ script を使う。

判定は次の 3 値のいずれかになる。

| 判定           | 条件                                                                           |
| -------------- | ------------------------------------------------------------------------------ |
| 並行状態にある | frontmatter に `feature_type` が 1 回だけ現れ、値が `temporary-feature` である |
| 並行状態にない | frontmatter を持たない、または frontmatter に `feature_type` が現れない        |
| 解析失敗       | 上記のいずれにも当てはまらない（下記の列挙）                                   |

解析失敗として扱うもの:

- 対象文書を読めない
- 先頭の `---` に対応する終端の `---` が無い
- `feature_type` が複数回現れ、値を一意に決められない
- `feature_type` の値が `temporary-feature` 以外である（[frontmatter_format.md][frontmatter-format] §1 は他の値を定義していない）

**キーの順序で判定結果が変わってはならない。** `frontmatter_format.md` §2.3 は `feature_type` と `doc_status` の併記を許可し、キーの順序を制約していない。`feature_note` はリスト値を持つため後続行がインデントされるが、これも `feature_type` の抽出に影響してはならない。規約が許可している書式のいずれかで解析が失敗する実装は、この契約に違反する。

解析失敗は「並行状態にない」と区別する（REQ-025 FNC-005）。並行状態にあるかを判定できないまま実装へ進むと、実装者は旧仕様に従って実装しうる。呼び出し側は、判定できないとき、先へ進まずに、対象のパスと理由を伝える。

### 一時マーカーの書き込み dl-ke96gq

マーカーを書く側は、AI の Edit に任せない。位置・綴り・重複・既存の frontmatter（`doc_link_id` 等）との共存は決定論的に決まるため、共有 script（`plugins/forge/scripts/doc_structure/add_feature_marker.py`）が書く。`/forge:start-requirements`（要件定義書）と `/forge:start-design`（設計書）が、マーカーを付ける箇所でこの script を呼ぶ。

- 付与する文言の正本は [frontmatter_format.md][frontmatter-format] §1.1 である。要件定義書と設計書で同じ文言を使うので、script は文書の種別を受け取らない。§1.1 の yaml ブロックを読んで書き込み、文言を複製しない
- 既存の frontmatter があればその内側へ足し、無ければ先頭に新設する。付与済みの文書には何もしない（冪等）
- 書き込んだ後、上の判定（`feature_marker.py` の関数）でマーカーを読み取れることを検証する。読み取れなければ、書き込みを取り消して失敗にする
- 付与前の文書が解析失敗のとき（綴りの誤り・終端の欠如等）は、書き換えずに失敗にする

[plan-principles-spec]: ../../../../plugins/forge/docs/plan_principles_spec.md "28e4d3e6770b DLID-t8jcg5jkb5mj"
[des-088]: ../../start-implement/design/DES-088_start_implement_design.md "e56703bbf534 DLID-f8gem0wa3ac4"
[req-024]: ../requirements/REQ-024_implementation_plan_spec.md "f1c15e9bfe0d DLID-zehb6ge71vgb"
[frontmatter-format]: ../../../../plugins/forge/docs/frontmatter_format.md "3ff3ec251d66 DLID-jtc4qnjwbdxf"
[additive-development-spec]: ../../../../plugins/forge/docs/additive_development_spec.md "3be39e634c1c DLID-cyrk9xr8vcap"
[req-025]: ../requirements/REQ-025_additive_development_spec.md "a78dcb08e87b DLID-8aaxgj88j28q"
