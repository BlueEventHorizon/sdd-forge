---
doc_link_id: DLID-42wh7646hjhq
---

# 計画書 デフォルトフォーマット DLID-89nwcbbnh6wz

プロジェクト固有の `plan_format.md` が見つからない場合に使用する汎用フォーマット。

作成原則: [plan_principles_spec.md][plan-principles-spec]

本文書は、計画書の形式と、複数のスキルが共有する `feature_marker.py` の並行状態判定の契約・`add_feature_marker.py` の一時マーカーの書き込みの契約を定義する開発文書である（配布物ではない）。AI はランタイムでこの文書を読まない。計画書を消費する `start-implement` の script の契約は、[DES-088][des-088] が定める。

## フォーマット選定理由 DLID-24jey4ez4zdd

<!-- satisfies: DLID-47mx8a943xcd(decc9d) -->

計画書は JSON を使用する。理由:

- タスクID・優先度・依存関係・ステータス等、全てが構造化データ
- `start-implement` が機械的にパース・更新する必要がある（タスク選択・依存チェック・完了更新）
- Markdown テーブルは AI によるパースが不確実（列幅崩れ・`<br>` 改行等）
- 生成・読取・検証を script（標準ライブラリ `json`）に一元化することで、AI がファイル形式を意識する必要をなくす

要件定義書・設計書は mermaid や自由記述を含むため Markdown を維持する。

---

## 追加 feature の計画書（frontmatter を付与しない） DLID-bj51jfdsfh51

<!-- satisfies: DLID-38kgmvzsazpq(cd9682) DLID-p6k9tmr74b91(97e738) -->

計画書には frontmatter を付与しない。差分 feature に属する計画書かどうかは、タスクの `design_section_ids` が指す設計の節を辿り、その節を持つ設計書、またはその節が充足の宣言で満たすとした要件の節を持つ要件定義書のいずれかに、`feature_type: temporary-feature` があるかで判定する。

要件への依拠リンクは実現関係ではなく、計画種別の判定には使わない。実装前の必読収集では、満たす要件と、依拠リンクが指す文書を、分けて集める（[DES-088 アルゴリズム][DLID-d84vr5bqpr5c]）。

トップレベルキーは `tasks` のみ許容する（それ以外の追加は 🟡 major 違反）。

差分開発の適用条件（§1）、実装期間中の旧仕様の扱い（§2）、merge の時期と手順（§4）は [additive_development_spec.md][additive-development-spec] が定める。

---

## JSON スキーマ DLID-wpnav2v7qbqd

<!-- satisfies: DLID-psw6bs9prnas(73dc37) DLID-8qjc3qxbgw1e(229691) -->

ファイル名: `{feature}_plan.json`

```json
{
  "tasks": [
    {
      "task_id": "TASK-001",
      "title": "タスクのタイトル",
      "priority": 90,
      "status": "pending",
      "design_section_ids": ["dl-a1b2c3", "dl-d4e5f6"],
      "depends_on": [],
      "group_id": null,
      "build_check": "per_task",
      "description": ["やるべきこと 1", "やるべきこと 2", "やるべきこと 3"],
      "acceptance_criteria": "受け入れ基準の記述",
      "required_documents": ["DLID-0123456789ab"],
      "required_files": ["path/to/feature_strategy.md", "src/foo.py"]
    }
  ]
}
```

計画書は、要件との対応も、要件の状態も持たない。要件と設計の対応の正本は設計書の充足の宣言、設計とタスクの対応の正本は `design_section_ids` である。要件の状態は、その要件の節を満たすと宣言した設計の節を受けるタスクの状態から、必要なときに求める。対応の持ち方は [plan_principles_spec.md][plan-principles-spec] に従う。

---

## フィールド定義 DLID-azv7wrdbxj39

### tasks DLID-90ptpxe2910n

<!-- satisfies: DLID-nm82ax96h21w(10d50b) DLID-150tzdrybmq1(e465f7) DLID-xbe5cg11v3b0(2246da) DLID-kzaq593wnrbw(841227) DLID-psw6bs9prnas(73dc37) DLID-8qjc3qxbgw1e(229691) -->

タスクの識別・優先度・依存を `task_id`・`priority`・`depends_on` で表し、進行状態を `status` で表す。タスクグループとビルド確認の時点は `group_id`・`build_check` で表す。設計の節から求められない必読文書とファイルは `required_documents`・`required_files` で指す。

| フィールド          | 型          | 必須 | 説明                                                                                                                |
| ------------------- | ----------- | ---- | ------------------------------------------------------------------------------------------------------------------- |
| task_id             | string      | Yes  | タスクID（`TASK-001` 形式）。計画書内で一意。空文字列・空白のみは不可                                               |
| title               | string      | Yes  | タスクのタイトル                                                                                                    |
| priority            | integer     | Yes  | 優先度 1-99                                                                                                         |
| status              | enum        | Yes  | `pending` / `in_progress` / `implemented` / `completed` / `failed`                                                  |
| design_section_ids  | string[]    | Yes  | このタスクが実現する設計の節の、文書検索の識別子の配列。1 個以上。文書 ID・パス・見出しの名前は使わない             |
| depends_on          | string[]    | Yes  | 依存するタスクID の配列。なければ `[]`                                                                              |
| group_id            | string/null | Yes  | タスクグループの ID と通し番号（`GROUP-001 (1/3)`）。独立したタスクは `null`                                        |
| build_check         | enum        | Yes  | `per_task`（完了時にビルドを確認）/ `skip`（確認しない）/ `on_group_complete`（タスクグループの最後のタスクで確認） |
| description         | string[]    | Yes  | やるべき内容の配列（1項目 = 1行）                                                                                   |
| acceptance_criteria | string/null | Yes  | 受け入れ基準。なければ `null`                                                                                       |
| required_documents  | string[]    | Yes  | `design_section_ids` から求められない必読の文書（用語集・ルール等）の、文書の識別子の配列。なければ `[]`            |
| required_files      | string[]    | Yes  | 文書の識別子を持たない必読のもの（実装戦略書・コード等）の、プロジェクトルートからの相対パスの配列。なければ `[]`   |

識別子の形式（`DLID-` か `dl-` で始まるか等）は、計画書の検査では確かめない。形式は文書検索の側が決めるものであり、解決できるかは実装のときに識別子を解決して確かめる。

---

## status の遷移 DLID-42csqzcr792e

`status` の値は、上の表のとおりである。各値の意味は [REQ-024 実行可能タスクの一意な決定][DLID-150tzdrybmq1] が、許される遷移と失敗の波及は [DES-088][des-088] 6.3 が定める。

---

## 優先度の目安 DLID-h1xnfsnj4tvj

<!-- satisfies: DLID-nm82ax96h21w(10d50b) -->

| 範囲  | 意味                                               |
| ----- | -------------------------------------------------- |
| 70-99 | 高: コアビジネスロジック・共通基盤・ブロッカー解消 |
| 40-69 | 中: 主要機能                                       |
| 1-39  | 低: UI・補助機能                                   |

---

## 漏れの検出 dl-pq6kpx

<!-- satisfies: DLID-psw6bs9prnas(73dc37) dl-cndd0w(cab5e6) dl-tpjbj0(8e4ac0) -->

`plugins/forge/scripts/plan/trace_links.py` が、節の識別子をたどり、要件・設計・計画の漏れと、要件の無い設計を検出する。`start-design`（要件漏れ・要件の無い設計）と `start-plan`（すべて）が使う。`update-db-specs` は、見直す対応を調べるのに使う。

要件と設計の対応は、設計書の充足の宣言が持つ。本文のリンクは、要件の中身に依拠する参照であり、要件を満たすことの表明ではないので、対応に数えない。`trace_links.py` は文書の本文を読まず、doc-link の照会の結果から判定する。

| 操作        | 引数                                                                                                                          | 出力（終了コード 0）                                                                                    |
| ----------- | ----------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------- |
| `documents` | `--output`                                                                                                                    | `documents_file`: 宣言された置き場の、全 feature の要件定義書と設計書のパスの JSON 配列を書いたファイル |
| `report`    | `--feature`（`--scope-paths` を併せてよい）か `--all`、`--documents-file`、`--satisfies`、`--sections`、`--plan-path`（任意） | 下の表の項目                                                                                            |

呼び出し元の AI は、`documents` → `doc-link:check-satisfies` → `doc-link:list-sections` → `report` の順に呼び、2 つの照会と `report` の `--documents-file` に同じファイルを渡す。`report` は、成功したら、そのファイルと 2 つの照会の結果ファイルを消す。文書を書き換えた後は `documents` から呼び直し、古い結果を使い回さない。

| 項目                                            | 母集団                                         | 判定                                                                                          |
| ----------------------------------------------- | ---------------------------------------------- | --------------------------------------------------------------------------------------------- |
| `requirement_omissions`（要件漏れ）             | feature の要件定義書の、葉の節                 | どの設計の節（全 feature）の充足の宣言にも無い（候補）                                        |
| `unsupported_design_sections`（要件の無い設計） | feature の設計書の、葉の節                     | 充足の宣言を持たない（候補）                                                                  |
| `design_omissions`（設計漏れ）                  | 要件の無い設計と同じ                           | どのタスクの `design_section_ids` にも無い（候補）。計画書が無ければ `null`                   |
| `plan_omissions`（計画漏れ）                    | 要件漏れでない要件の節                         | その節を満たす設計の節が、どのタスクの `design_section_ids` にも無い。計画書が無ければ `null` |
| `reviews`（見直す対応）                         | feature の設計の節が持つ対応                   | 確かめた後に要件が変わった、または、まだ確かめていない                                        |
| `migration_required`（移行が要る設計書）        | feature の設計書と、その要件を本文で指す設計書 | 本文に要件の節の識別子が直接書かれている。空でなければ、4 つの漏れは `null` とする            |

葉の節は、子の見出しを持たない節である。母集団は、文書の種別（`spec_type`）や、基本と詳細を分けて書いているかによらない。

- 要件漏れ・要件の無い設計・設計漏れは候補である。要件でない節（概要・用語など）は要件漏れに、特定の要件を実現しない節（基本設計の全体像・全体に共通の約束・テスト設計など）は要件の無い設計に、タスクが実現するものではない節（基本設計の全体像など）は設計漏れに入るので、当否は呼び出し元の AI が要件と設計を読んで確かめる。基本要件（全体の概要のように、どの設計も知っているべきもの）の節は、要件でないとして片づけず、宣言が無くても、設計全体が満たすことを確かめる
- feature をまたいで数える。ある feature の設計書が、別の feature の要件を実現することがあるためである
- 照合は節の識別子の完全一致とする。節の親子を対応に数えない。漏れの側に倒すためである
- 基本設計の節の宣言も、要件を受ける設計の節として数える。基本設計だけで受ける要件は、その基本設計の節をタスクの `design_section_ids` に入れて受ける

次のどれかがあれば、判定せず、終了コード 1 と `errors`（箇所と理由の自然文）を返し、渡されたファイルを残す。黙って漏れに数えたり外したりしない。

- 対象の文書が、照会の結果に現れない、または調べられなかった文書に入っている
- 充足の宣言に誤りがある、または宣言が要件定義書の節でないものを指している
- 確認の記録のある宣言が、子を持つ設計の節にある
- 調べる feature の文書に、識別子の無い見出しがある

---

## `feature_marker.py` の並行状態判定の契約 DLID-59s7z6h118sr

### frontmatter の解析 DLID-5yq8gcm2pq9m

<!-- satisfies: DLID-p6k9tmr74b91(97e738) DLID-en3j2psrybjm(5b6680) -->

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
- `feature_type` の値が `temporary-feature` 以外である（[frontmatter_format.md feature_type][DLID-64qm6d9a3mg5] は他の値を定義していない）

**キーの順序で判定結果が変わってはならない。** `frontmatter_format.md` §2.3 は `feature_type` と `doc_status` の併記を許可し、キーの順序を制約していない。`feature_note` はリスト値を持つため後続行がインデントされるが、これも `feature_type` の抽出に影響してはならない。規約が許可している書式のいずれかで解析が失敗する実装は、この契約に違反する。

解析失敗は「並行状態にない」と区別する。並行状態にあるかを判定できないまま実装へ進むと、実装者は旧仕様に従って実装しうる。呼び出し側は、判定できないとき、先へ進まずに、対象のパスと理由を伝える。

### 一時マーカーの書き込み dl-ke96gq

<!-- satisfies: DLID-p6k9tmr74b91(97e738) -->

並行状態を機械可読にするマーカーは、AI の Edit に任せない。位置・綴り・重複・既存の frontmatter（`doc_link_id` 等）との共存は決定論的に決まるため、共有 script（`plugins/forge/scripts/doc_structure/add_feature_marker.py`）が書く。`/forge:start-requirements`（要件定義書）と `/forge:start-design`（設計書）が、マーカーを付ける箇所でこの script を呼ぶ。

- 付与する文言の正本は [frontmatter_format.md 要件・設計のマーカー][DLID-k0zm5s43evq4] である。要件定義書と設計書で同じ文言を使うので、script は文書の種別を受け取らない。§1.1 の yaml ブロックを読んで書き込み、文言を複製しない
- 既存の frontmatter があればその内側へ足し、無ければ先頭に新設する。付与済みの文書には何もしない（冪等）
- 書き込んだ後、上の判定（`feature_marker.py` の関数）でマーカーを読み取れることを検証する。読み取れなければ、書き込みを取り消して失敗にする
- 付与前の文書が解析失敗のとき（綴りの誤り・終端の欠如等）は、書き換えずに失敗にする

[plan-principles-spec]: ../../../../plugins/forge/docs/plan_principles_spec.md "0b5aae5b57ed DLID-t8jcg5jkb5mj"
[des-088]: ../../start-implement/design/DES-088_start_implement_design.md "60a65099bd3e DLID-f8gem0wa3ac4"
[additive-development-spec]: ../../../../plugins/forge/docs/additive_development_spec.md "755fb7f9f467 DLID-cyrk9xr8vcap"
[DLID-150tzdrybmq1]: ../requirements/REQ-024_implementation_plan_spec.md#実行可能タスクの一意な決定-dlid-150tzdrybmq1 "e465f7907539 DLID-150tzdrybmq1"
[DLID-d84vr5bqpr5c]: ../../start-implement/design/DES-088_start_implement_design.md#63-アルゴリズム-dlid-d84vr5bqpr5c "0fc0e10a9d0e DLID-d84vr5bqpr5c"
[DLID-64qm6d9a3mg5]: ../../../../plugins/forge/docs/frontmatter_format.md#1-feature_type差分-feature-の一時マーカー-dlid-64qm6d9a3mg5 "9c559e823e39 DLID-64qm6d9a3mg5"
[DLID-k0zm5s43evq4]: ../../../../plugins/forge/docs/frontmatter_format.md#11-要件定義書設計書markdown-dlid-k0zm5s43evq4 "a250b8bc4909 DLID-k0zm5s43evq4"
