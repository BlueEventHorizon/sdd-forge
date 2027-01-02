---
doc_link_id: DLID-s1ds8dcyfn7p
---

# DES-010 create-* スキル オーケストレータ化設計書 DLID-dr1pscmyyp6b

## 1. 概要 DLID-rv94hqqtj274

start-design / start-plan / start-requirements の 3 スキルは、review スキルと同じオーケストレータパターンで構成する。共通のコンテキスト収集フレームワークを抽出し、各スキルの SKILL.md をオーケストレータとして配置する。

---

## 2. アーキテクチャ概要 DLID-bt8tcf4e4pbr

### 2.1 オーケストレータ構造 DLID-09t4dw1r0e2y

```
┌──────────────────────────────────────┐
│ start-design (オーケストレータ)       │
│  ├ 事前準備（前提確認）                │
│  ├ 入力の収集 ──┬── 要件定義書の特定    │  ← 文脈から特定（agent を使わない）
│  │               └── ルールの検索        │  ← /forge:query-db-rules を直接呼ぶ
│  ├ 収集結果の統合・表示                │
│  ├ 文書作成（メインコンテキスト）         │
│  ├ /forge:review → AIレビュー         │
│  └ 完了処理                            │
└──────────────────────────────────────┘
```

### 2.2 責務分担 DLID-vw9r909jdsj7

<!-- satisfies: DLID-z95x19p40s6p(054c07) DLID-cebcwgcfajye(c931e2) -->

| 役割                 | 実行場所                                              | 責務                                                                                                    |
| -------------------- | ----------------------------------------------------- | ------------------------------------------------------------------------------------------------------- |
| オーケストレータ     | メインコンテキスト                                    | 前提確認、進行管理、ユーザー対話、判断分岐                                                              |
| 文書検索             | メインコンテキスト（Skill ツール）                    | `/forge:query-db-specs` / `/forge:query-db-rules` を直接呼び、仕様書・ルールを特定する                  |
| 既存コード収集 Agent | 汎用 Agent (general-purpose)                          | 既存コードの探索 → return value（markdown リスト）で返却                                                |
| 文書作成             | メインコンテキスト                                    | 収集結果を参照し、ユーザーと対話しながら文書を作成                                                      |
| AIレビュー           | `/forge:review --target {差分ファイル} --auto` に委譲 | レビュー+自動修正（差分のみ対象）                                                                       |
| 後処理               | メインコンテキスト                                    | レビュー後、`/forge:update-db-specs` による ToC 更新、`/anvil:commit` による commit/push 確認、完了案内 |

> **設計判断**: 文書作成はメインコンテキストで実行する。理由: ユーザーとの対話（AskUserQuestion）が頻繁に発生し、Agent ツールで起動した隔離 context（汎用 Agent・カスタム Agent のいずれも）では対話ができないため。

---

## 3. 共通コンテキスト収集フレームワーク DLID-594p7wtejzgg

### 3.1 概要 DLID-8k06jb24sm0m

<!-- satisfies: DLID-z95x19p40s6p(054c07) -->

3 スキルに共通する「参考文書の収集」処理を標準化する。収集は 2 種類ある。

| 収集                       | 手段                                                                    | 実行場所           |
| -------------------------- | ----------------------------------------------------------------------- | ------------------ |
| 文書検索（仕様書・ルール） | `/forge:query-db-specs` / `/forge:query-db-rules` を Skill ツールで呼ぶ | メインコンテキスト |
| 既存コードの探索           | 汎用 Agent が `Grep` / `Glob` で探す                                    | 隔離 context       |

文書検索に Agent を挟まない。検索の途中で利用者への確認（索引の更新など）が要ることがあり、Agent の中からは確認を出せないためである。

どの収集を行うかはスキルごとに異なる（§4）。start-design は、要件定義書を置き場から決定論的に特定するため、検索で集めるのはプロジェクトのルールだけである。

### 3.2 収集結果の受け渡し DLID-x938ggdm1j1v

<!-- satisfies: DLID-1t4eyat3jpvp(5026d7) -->

create-* スキルは**セッションディレクトリを使用しない**。文書検索の結果は検索スキルの出力（関連する文書とセクションを DLID で示す一覧）として、既存コード収集 agent の結果は **return value**（markdown bullet list）として、オーケストレータが main AI コンテキストに直接保持する（agent の return value は [DES-022][des-022] 並列 agent 出力契約に従う）。

検索結果はパスを持たない。オーケストレータは、読む文書 ID・セクション ID を `doc-link:read-sections --paths-only` に渡して、読む時点の文書のパスと行の範囲を得て、その範囲を読む。関連するかもしれないと返された文書は、オーケストレータが読んで、要るものだけを使う。

return value の形式（例）:

```
## 既存実装 (N 件)
- `src/auth/LoginService.swift` — ログイン処理の既存実装
```

### 3.3 既存コード収集 agent の指示方式 DLID-xjfj833rxmmz

#### インライン prompt による自己完結性の確保 DLID-8hqa0500qbvd

<!-- satisfies: DLID-svjw8ytshy64(8d0e5f) -->

agent への指示は、SKILL.md（またはモード別ワークフロー文書）にインラインで記述した prompt テンプレートで渡す。テンプレートには以下を含め、agent は prompt だけで自己完結して動作する:

1. **検索目的**: 解析対象・作業種別を埋め込んだ目的文
2. **検索手段**: `Grep` / `Glob` の探索手順
3. **出力契約**: return value の markdown 形式（見出し + bullet list、件数上限）

### 3.4 収集の順序と統合 DLID-qttrvs40e53e

<!-- satisfies: DLID-1t4eyat3jpvp(5026d7) -->

```mermaid
sequenceDiagram
    participant O as オーケストレータ
    participant S as 仕様書の検索スキル
    participant R as ルールの検索スキル
    participant C as 既存コード収集 agent

    O->>S: 仕様書を検索
    S-->>O: 仕様書の文書・セクションの DLID の一覧
    O->>R: ルールを検索
    R-->>O: ルールの文書・セクションの DLID の一覧
    opt 既存コードを探索するモード
        O->>C: code 探索を委譲
        C->>C: Grep/Glob で探索
        C-->>O: return value（既存実装リスト）
    end

    O->>O: 収集結果の統合・表示
    O->>O: 文書作成フェーズへ
```

図は収集の全種類を示す。スキルごとに行う収集は §4 が定める。

### 3.5 失敗時の扱いと表示 DLID-ecx9m53ymvs3

- **文書検索が失敗した**: 後続の工程へ進まない。エラーの内容を利用者に報告して指示を待つ
- **文書検索が行われなかった**（索引が未整備で、整備が見送られた）: 検索スキルは失敗として返さないが、呼び出した側はルールや仕様を得ていない。後続の工程へ進まず、その事実を利用者に報告して指示を待つ
- **既存コード収集 agent がエラー終了した**: 後続の工程へ進まない。エラーの内容を利用者に報告して指示を待つ
- **検索・探索の結果が 0 件**: 失敗ではなく、正しい結果である。後続の工程に進む

収集に失敗したまま後続の工程へ進まないのは、プロジェクトのルールや仕様を欠いたまま文書を作ると、欠けたことが成果物から見えなくなるためである。

この扱いは、コンテキスト収集のフェーズの外でオーケストレータが検索スキルを呼ぶ箇所にも当たる（start-design の Phase 3「既存の仕様との重なりの確認」、start-plan の Phase 2「関連する既存の仕様書の検索」）。

収集の完了後、オーケストレータは結果を Progress Reporting 規約（5 件以下は全件表示、6 件以上は先頭 3 件 + 省略）に従ってユーザーに表示する:

```
### ✅ コンテキスト収集完了

**specs (N件)**
- DLID-xxxxxxxxxxxx [yes] ログイン機能の要件定義書
- DLID-yyyyyyyyyyyy [maybe] 既存設計書

**rules (N件)**
- DLID-zzzzzzzzzzzz [yes] 設計書作成ワークフロー

**code (N件)**
- `src/auth/LoginService.swift` — ログイン処理の既存実装
- ... 他 N件
```

---

## 4. スキル別設計 DLID-jsc1res7bbed

各スキルのフェーズ構成と、コンテキスト収集の適用マトリクスを定義する。

### 4.1 start-design DLID-5t4zehyzcgv3

フェーズ構成は [DES-018][des-018] を正本とする。入力の収集は次のとおり。

#### 入力の収集 DLID-8q9m48m16szv

<!-- satisfies: DLID-z95x19p40s6p(054c07) -->

| 入力                 | 必須 | 取得方法                                                                                                        |
| -------------------- | ---- | --------------------------------------------------------------------------------------------------------------- |
| 要件定義書           | ○    | 会話の文脈から特定する（agent を使わない）。分からなければ利用者に尋ね、置き場に 1 件も無ければ案内して終了する |
| プロジェクトのルール | ○    | オーケストレータが `/forge:query-db-rules` を Skill ツールで直接呼んで特定する                                  |

既存の実装は、ここでは集めない。基本設計の後の照合（Phase 3）で、設計の観点から探す。

---

### 4.2 start-plan DLID-7r2d232cbg8r

#### フェーズ構成 DLID-0n5y4yb2nym8

<!-- satisfies: DLID-z95x19p40s6p(054c07) DLID-cebcwgcfajye(c931e2) -->

```
事前準備 [MANDATORY]
├── Step 1: .doc_structure.yaml の確認
├── Step 2: Feature 名の確定
├── Step 3: 出力先の解決・モード判定（新規/更新）
└── Step 4: defaults 読み込み

Phase 1: コンテキスト収集 [MANDATORY]（検索スキルを直接呼ぶ）
├── 1.1: /forge:query-db-specs → 要件定義書・設計書
├── 1.2: /forge:query-db-rules → 計画書ルール
└── 1.3: 収集結果の確認・表示

Phase 2: 文書の読み込み [MANDATORY]
├── 収集済みの要件定義書・設計書を Read
└── /forge:query-db-specs → 関連する既存の仕様書（検索スキルを直接呼ぶ）

Phase 3: 実装戦略の策定 [MANDATORY]

Phase 4: 計画書の作成・更新 [MANDATORY]
├── 更新モード: 既存作業の確認
├── 設計書からタスクを抽出 [MANDATORY]
├── 計画書の作成・更新
└── 完全性チェック [MANDATORY]

Phase 5: AIレビュー [MANDATORY]（--auto モード）
└── /forge:review --target {差分ファイル} --auto

完了処理
├── /forge:update-db-specs
├── /anvil:commit
└── 完了案内
```

#### コンテキスト収集の適用マトリクス DLID-cmphr8kzpzj3

<!-- satisfies: DLID-cf9v4hahqs5p(79593b) -->

| 収集             | 必須 | 収集内容                                                                                                                       |
| ---------------- | ---- | ------------------------------------------------------------------------------------------------------------------------------ |
| 仕様書の検索     | ○    | Phase 1: 要件定義書 + 設計書（対象 Feature）。Phase 2: 関連する既存の仕様書（対象 Feature の文書を除く。実装戦略の策定の入力） |
| ルールの検索     | ○    | 計画書フォーマット（あれば）                                                                                                   |
| 既存コードの探索 | ✕    | 収集 agent は使わない。既存コードは、Phase 3 の実装戦略の策定で、オーケストレータが自分で読む（[DES-019][des-019]）            |

---

### 4.3 start-requirements DLID-nrgfa8zy309t

フェーズ構成は [DES-017][des-017] を正本とする。コンテキスト収集は次のとおり。

#### 既存コード収集 agent の適用マトリクス DLID-a7qcmtpn4jjb

<!-- satisfies: DLID-z95x19p40s6p(054c07) -->

| agent | interactive | reverse-engineering | from-figma | 収集内容                           |
| ----- | ----------- | ------------------- | ---------- | ---------------------------------- |
| code  | 使わない    | ○                   | 使わない   | ソースコード探索（要件抽出の起点） |

文書検索には、オーケストレータが Skill ツールで直接呼ぶ `/forge:query-db-rules` と `/forge:query-db-specs` を使う。ルール文書は全モードで検索する。

- interactive は事前一括収集を行わず、対話で必要になってから検索する。完全新規のときだけ、既存仕様の検索を省略する
- reverse-engineering と from-figma は、完全新規かどうかにかかわらず、事前準備で既存仕様を検索する。reverse-engineering では既存の要件定義書を、from-figma では既存の要件定義書と設計書を確認する

> **設計判断**: start-requirements の interactive モードでは既存コード収集 agent を使わない。
> 要件定義は「何を実現するか」を定義する工程であり、既存実装への過度な依存は避ける（[REQ-001][req-001] オーケストレータパターン要件の設計原則「What に集中」に準拠）。既存コードの確認は、関連する既存機能と影響範囲の特定に必要な範囲にとどめる。

#### reverse-engineering のコンテキスト収集シーケンス DLID-57hsvrr9bw30

```mermaid
sequenceDiagram
    participant O as オーケストレータ
    participant R as ルールの検索スキル
    participant S as 仕様書の検索スキル
    participant C as 既存コード収集 agent

    Note over O: reverse-engineering モード
    O->>R: ルールを検索
    R-->>O: ルールの文書・セクションの DLID の一覧
    O->>S: 既存の仕様書を検索
    S-->>O: 仕様書の文書・セクションの DLID の一覧
    O->>C: code 探索（ソースコード）
    C-->>O: return value（ソースコードリスト）
```

---

## 5. 使用する既存コンポーネント DLID-q5rc0qam082w

| コンポーネント                         | ファイルパス                                                  | 用途                                   |
| -------------------------------------- | ------------------------------------------------------------- | -------------------------------------- |
| コンテキスト収集タスク仕様             | `docs/specs/forge/design/DES-013_context_gathering_design.md` | タスク一覧・スキル別適用マトリクス     |
| query-db-specs / query-db-rules スキル | `plugins/forge/skills/query-db-{specs,rules}/SKILL.md`        | オーケストレータが直接呼ぶ文書検索     |
| Progress Reporting 規約                | review/SKILL.md 内                                            | 5件以下全件表示、6件以上は先頭3件+省略 |

---

## 6. セッション不使用の設計判断 DLID-jr9egq4jdkb5

<!-- satisfies: DLID-1t4eyat3jpvp(5026d7) -->

create-* スキルは**セッションディレクトリを使用しない**。理由:

- フェーズ間の中間成果物を複数 worker で共有する必要がない（収集結果は main AI コンテキストに保持し、成果物は出力先ディレクトリへ直接書き出す）
- 直線的ワークフローであり、中断時は最初からやり直す方が効率的（再開すべき中間状態を持たない）

[des-018]: DES-018_create_design_workflow_design.md "4f04d6b3cb0e DLID-zfh5q9h29c8y"
[des-019]: DES-019_create_plan_workflow_design.md "255b167fd3e9 DLID-1585cw3yt8pa"
[des-017]: DES-017_create_requirements_workflow_design.md "3b1c8b13699a DLID-vzcznbpypja0"
[des-022]: DES-022_parallel_agent_output_contract_design.md "0aa46b42f1fd DLID-5h7wqxcknyha"
[req-001]: ../requirements/REQ-001_orchestrator_pattern.md "fcdb7d38fdd2 DLID-ct64b13ee182"
