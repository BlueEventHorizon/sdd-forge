---
doc_link_id: DLID-j50s0xwkwx00
---

# DES-084 reviewer と受け渡し機構 設計書 DLID-6e1dbyw7qqz4

## 1. 概要 DLID-vbe7n0w13fam

[REQ-029][req-029] のうち、レビューの開始から reviewer の区間までの受け渡し・採番・書き出しと終了の値・本体の仕事と、[REQ-027][req-027] を実現する設計を定める。

本書が定める流れは、**1 つの単位についての流れ**である。対象が大きいとき、本体は対象を単位に分け、単位ごとに本書の流れを回す。単位の編成と、全単位への一括の操作（公開・読み出し・ラウンドの進行・削除）は、[DES-066][des-066] が定める。reviewer の契約（受け取るもの・書き出すもの・終了の値）は、単位が 1 つでも複数でも同じである。

**主体はスキルとエージェント（本体・reviewer）である。その間を取り持つのが JSON と script であり、これらをクラスとして説明する。** シーケンスが全体の流れを示し、クラスごとに責務・入出力を定める。

| 範囲                 | 内容                                                  | 章 |
| -------------------- | ----------------------------------------------------- | -- |
| シーケンス           | 使う reviewer の決定から、reviewer の区間まで         | §2 |
| クラス図             | 主体と、JSON・script の関係                           | §3 |
| スキル・エージェント | 本体（reviewer を起こすまで）、reviewer               | §4 |
| JSON                 | 置き場、依頼、所見の結果、終了の値、`finding_id`      | §5 |
| script               | 共通の約束と、script ごとの責務・入出力・動作・エラー | §6 |

設計の骨格は次の 3 点である。

1. **JSON は script が書く。** AI は書けず、script が返したパスの JSON を直接読む（[REQ-029 FNC-302][req-029-fnc-302]・[FNC-303][req-029-fnc-303]）。
2. **script は決定論で済む処理だけを担う。** 識別値、採番、封緘である。何を所見として挙げるかは reviewer が、レビューの進め方は最終決定者である本体が判断する（[REQ-029 FNC-312][req-029-fnc-312]）。
3. **reviewer の定義に渡す script は、`--kind` を固定したラッパーだけにする。** reviewer の定義には、所見以外を書く口が現れない。[REQ-027 FNC-301][req-027-fnc-301] が定める「script の呼び方」を、この形にする設計判断である。

## 2. シーケンス DLID-0vngzm7zyfx6

図の S 番号は、§4 と §6 の説明と同じである。S4・S5 は script を呼ばない（AI の判断、または起動である）。S2 の対象の列挙と単位の編成、S3 の公開は、§4.1 の script が行う。「書く」は script が JSON を書く処理、「直接読む」は AI が JSON を読む処理で、どちらも自分の処理である。reviewer は、ラウンドごとに 1 回起動される。

```mermaid
sequenceDiagram
    participant Body as 本体
    participant R as reviewer
    participant Sc as script

    Body->>Sc: S1 resolve_review_backend.py
    Sc-->>Body: 候補と retains_context
    Body->>R: S1 可用性検査
    R-->>Body: available, missing
    Body->>Sc: S2 resolve_targets.py・measure_files.py・begin_units.py・add_unit.py
    Sc-->>Body: 対象のファイル、単位の一覧
    Body->>Body: S2 持ち分と関連文書の単位に編成し、依頼の値をそろえる
    Body->>Sc: S3 publish_units.py
    Sc->>Sc: 単位ごとに publish_request.py が依頼を書く
    Sc-->>Body: 単位ごとの review_id, round_number=1
    alt S4 retains_context が true
        Note over Body: 本書の範囲外（§4.1）
    else S4 retains_context が false
        Body->>R: S5 review_id, round_number
        R->>Sc: S6 reviewer_resolve_request
        Sc-->>R: 依頼のパス
        R->>R: S6 依頼を直接読む
        R->>Sc: S7 resolve_review_docs.py
        Sc-->>R: 種別
        R->>R: S7 対象を読み、所見を確定させる
        R->>Sc: S8 reviewer_add_finding ×n
        Sc->>Sc: 所見を書く
        Sc-->>R: finding_id
        R->>Sc: S9 reviewer_finish または reviewer_abort
        Sc->>Sc: 所見の exit を書く
        Sc-->>R: 完了
        R-->>Body: 完了
    end
```

**エラーフロー:** reviewer が `target_unreadable` で終えたとき、または書き出さずに終えたとき、所見の結果は `resolve_review_path.py` で読み出せない（§5.4）。

## 3. クラス図 DLID-wvq7y3ksxx2n

主体（スキル・エージェント）と、その間を取り持つ JSON・script の関係である。点線は script が JSON を読む処理、太線は AI が JSON を直接読む処理、実線は script が JSON を書く処理を表す。ラッパーは、主体から script への矢印の上に名前を書く（§6.6）。

```mermaid
flowchart LR
    Body["本体（review SKILL）"]
    R["reviewer（reviewer.md）"]

    subgraph SB["script（本体専用）"]
        Bk["resolve_review_backend.py"]
        Tg["resolve_targets.py"]
        Ms["measure_files.py"]
        Bu["begin_units.py"]
        Au["add_unit.py"]
        Pu["publish_units.py"]
        Rq["publish_request.py"]
    end

    subgraph SC["script（共有）"]
        Ap["append_result.py"]
        Sl["seal_result.py"]
        Rs["resolve_review_path.py"]
        Dt["resolve_review_docs.py"]
    end

    subgraph J["JSON"]
        JR[("依頼")]
        JF[("所見の結果")]
    end

    Body --> Bk
    Body --> Tg
    Body --> Ms
    Body --> Bu
    Body --> Au
    Body --> Pu
    Pu --> Tg
    Pu --> Rq
    R -->|"reviewer_resolve_request"| Rs
    R -->|"reviewer_add_finding"| Ap
    R -->|"reviewer_finish / reviewer_abort"| Sl
    R --> Dt

    Rq --> JR
    Ap --> JF
    Sl --> JF
    Rs -.-> JR
    Rs -.-> JF

    R ==> JR
```

- 依存の向きは、主体 → script → JSON の一方向である。script 同士は呼び合わない（ラッパーが基本の script を呼ぶ関係と、`*_units.py`（`publish_units.py`・`resolve_units.py`・`advance_units.py`・`delete_units.py`）が 1 つの単位に対する script を単位ごとに呼ぶ関係を除く）。
- `append_result.py` は、採番のために、全ラウンドの結果の JSON を読む（点線は省略している）。
- **共有の枠は、[DES-083 §3][des-083-s3] にも同じものを描く。** 共有の枠の構成（どの script を含むか）を変えるときは、両方の図を同時に直す。

## 4. スキル・エージェント DLID-yek9bknzdtzy

### 4.1 review 本体 DLID-2kbjb8vdva8t

`plugins/forge/skills/review/SKILL.md` が持つ（[REQ-029 FNC-314][req-029-fnc-314]）。本体は最終決定者である（[REQ-029 FNC-312][req-029-fnc-312]）。本節は、レビューを始めて reviewer を起こすまでの本体の仕事を定める。

#### 定義が持つもの DLID-dgmnrmykd4kk

| 持つもの        | 内容                                                                                                                                                                                                                                                                                                                                                                                                                                                     |
| --------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| script の呼び方 | 対象の列挙と単位の編成・公開は `resolve_targets.py`・`measure_files.py`・`begin_units.py`・`add_unit.py`・`publish_units.py`（[DES-066 §3.15][des-066-s3-15]。`begin_units.py`・`add_unit.py`・`publish_units.py` は第 1 引数に `${CLAUDE_PROJECT_DIR}` を渡し、`measure_files.py` は渡さない。単位ごとの依頼の公開は `publish_units.py` が `publish_request.py` を呼んで行う）、`resolve_review_backend.py`（`--project-root "${CLAUDE_PROJECT_DIR}"`） |
| 本体の判断      | 下記                                                                                                                                                                                                                                                                                                                                                                                                                                                     |

#### 本体の仕事 DLID-8nn47g2ahr2y

| S | 仕事                                                             | 呼ぶ script                                                               | 要件                                                                                                                                                                           |
| - | ---------------------------------------------------------------- | ------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| 1 | 使う reviewer を決め、`retains_context` を得る                   | `resolve_review_backend.py`                                               | [REQ-029 FNC-316][req-029-fnc-316]                                                                                                                                             |
| 2 | 対象を列挙し、持ち分と関連文書の単位に編成し、依頼の値をそろえる | `resolve_targets.py`・`measure_files.py`・`begin_units.py`・`add_unit.py` | [REQ-029 FNC-303][req-029-fnc-303]・[FNC-304][req-029-fnc-304]・[FNC-402][req-029-fnc-402]・[FNC-403][req-029-fnc-403]・[FNC-404][req-029-fnc-404]・[FNC-408][req-029-fnc-408] |
| 3 | 単位ごとに依頼を作って公開する                                   | `publish_units.py`（単位ごとに `publish_request.py`）                     | [REQ-029 FNC-302][req-029-fnc-302]・[FNC-303][req-029-fnc-303]                                                                                                                 |
| 4 | `retains_context` で流れを分ける                                 | —                                                                         | [REQ-029 FNC-316][req-029-fnc-316]                                                                                                                                             |
| 5 | 全単位の reviewer を並行に起動する                               | —                                                                         | [REQ-029 FNC-302][req-029-fnc-302]                                                                                                                                             |

S1・S2・S4 はレビューに 1 回行う（S2 の値のそろえは全単位に同じ内容）。S3 は `publish_units.py` を 1 回呼んで全単位の依頼を公開し、その中で `publish_request.py` を単位ごとに呼ぶ。S5 は単位ごとに行う。

#### 判断の内容 DLID-j4rm8vfwkhq6

- **依頼の組み立て（S2）:** 対象は、本体が script で列挙して持ち分に分け、単位を編成する（[DES-066 §3.12][des-066-s3-12]・[§3.13][des-066-s3-13]）。`--branch` の base ブランチは AskUserQuestion で確認し、対象の列挙の起点にする。`focus` / `scope` を抽出し、Write ツールで `<project_root>/.temp/forge/review/review_focus.txt`・`review_scope.txt` に書く。参照用の文書は、単位ごとに `/forge:query-db-rules` / `/forge:query-db-specs` の結果を用いる（呼び出し元から渡された規範があれば加える）。`references` は target 種別で絞らない。どの種別が対象に含まれるかは reviewer が判定するので、依頼を組み立てる時点では確定しない。全種別分を問い合わせて渡し、reviewer が該当するものを使う。依頼の組み立ては script が行い、本体は値を渡すだけである（[REQ-029 FNC-303][req-029-fnc-303]）。持ち分と検索結果のパスは、プロジェクトルートからの相対パスで得られる。本体は `${CLAUDE_PROJECT_DIR}/` を前置して絶対パスにしてから `add_unit.py` に渡す（依頼を公開する `publish_request.py` は絶対パス以外を受け付けない。[REQ-029 FNC-303][req-029-fnc-303]・[DM-304][req-029-dm-304]）。

#### 使う reviewer と `retains_context`（S1・S4） DLID-e6ghqr70k1sf

要件は、reviewer の実行主体を「バックエンド」と呼ぶ（[REQ-029 FNC-316][req-029-fnc-316]）。バックエンドは reviewer そのものであり、本体と reviewer の間に別の層があるわけではない。本体は、レビューを始める前に、使うバックエンドを決め、その `retains_context` を得る。

| 項目              | 内容                                                                                                                                                                                         |
| ----------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 本体 → reviewer   | `review_id` と `round_number` を渡す。依頼本文を運ばない                                                                                                                                     |
| reviewer → 本体   | 完了したかどうか。所見を解釈しない                                                                                                                                                           |
| 可用性検査        | 各 reviewer（バックエンド）が持つ（[REQ-013 FNC-1318][req-013-fnc-1318]）。本体は順序だけを名前として持つ                                                                                    |
| `retains_context` | `resolve_review_backend.py` が候補とともに返す。値はバックエンドごとに固定で、script が持つ。本体は開始前に 1 回だけ受け取り、そのレビューの間保持する（[REQ-029 FNC-316][req-029-fnc-316]） |

`false` の場合が本書の流れ（reviewer は毎ラウンド新しく起こされ、毎ラウンド同じ依頼を読む）である。`true` の場合は分岐し、その先は別の要件定義書・設計書が定める（Issue #67）。現状 `true` を返すバックエンドは無い。

### 4.2 reviewer DLID-9g02qf2eewvf

`plugins/forge/agents/reviewer.md` が持つ（[REQ-027 FNC-301][req-027-fnc-301]）。reviewer は依頼 JSON を直接読むが、JSON を生成しない。出力値は script に渡すだけである。

#### 定義が持つもの DLID-vxv75vnn4nmj

| 持つもの                  | 内容                                                                                                                                                                                                                                                        |
| ------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| script の呼び方           | `reviewer_*` のラッパー 4 本と `resolve_review_docs.py`（§6.9）。第 1 引数に `${CLAUDE_PROJECT_DIR}` を置く（プロジェクトルートを明示して渡し、置き場の基点を作業ディレクトリに依存させない）。`resolve_review_docs.py` へは、対象の全件のパスを 1 回で渡す |
| 依頼の各項目の扱い        | 項目が何であり、どう扱うか。持たないときにどう扱うか（`focus` / `scope` / `references` は持たないことがある）                                                                                                                                               |
| 対象の読み方              | 持ち分のファイルを全文読む（下記）                                                                                                                                                                                                                          |
| target 種別ごとに読む文書 | 全 target 種別に共通の規範の写し（原本から機械生成。下記）と、`resolve_review_docs.py` が返す一覧の文書を、すべて読む指示（下記）                                                                                                                           |
| 所見として何を述べるか    | 何を問題として挙げ、どこまで書くか                                                                                                                                                                                                                          |

#### 対象を読む DLID-fdcms6sasprr

本体が組み立てる依頼は、持ち分のファイルを `paths` に持つ（[DES-066 §3.4][des-066-s3-4]）。reviewer は持ち分のすべてを全文読む（[REQ-027 FNC-306][req-027-fnc-306]）。対象を確定せず、ディレクトリの展開も差分からの確定もしない。

**参照用の文書（`references`）の読み方:** `references` には、プロジェクトの規範と、持ち分に関連する文書の両方が載る。いずれも文書ごと読み飛ばさない。規範は本文を読み、関連文書は持ち分との照合に要る節を読んでよい。規範は違反の検出に使い、関連文書は持ち分との食い違いの照合に使う。所見の位置は持ち分（`paths`）の中に限る。関連文書は持ち分ではないので、所見の対象にしない。reviewer は関連文書を自分で探さない。`reviewer.md` は、この読み方を `references` の項目の扱いに 1 回だけ書く。

#### target 種別を判定する DLID-yzxr4kaexdtj

先に設定を引いて種別を決め、決まらないものと細分が要るものだけファイルを読む（[REQ-027 FNC-307][req-027-fnc-307]）。

```mermaid
flowchart TB
    A["対象（全件を 1 回で渡す）"] --> B["resolve_review_docs.py に問う"]
    B --> C{"種別が返るか"}
    C -->|"plan"| D["plan とする"]
    C -->|"requirement / design / adr"| E["ファイルを読む"]
    E --> F{"UI を扱う文書か"}
    F -->|"はい"| G["uxui とする"]
    F -->|"いいえ"| H["返った種別とする（adr は design とする）"]
    C -->|"返らない"| I["ファイルを読む"]
    I --> J{"ソースコードか"}
    J -->|"はい"| K["code とする"]
    J -->|"いいえ"| L["共通の文書だけで見る"]
```

- **`resolve_doc_structure.py` の口:** パスを 1 つ受け取り、`.doc_structure.yaml` の specs の宣言から `design` / `plan` / `requirement` / `adr` を返す（宣言の値をそのまま返す）。宣言に合わないパスには、種別を返さない。この口は設定の解釈だけを担い、target 種別への読み替えを持たない。新設せず既存の script を改修するのは、設定を解釈する箇所を 1 つに保つためである（§6.8）。
- **`resolve_review_docs.py` の役割:** reviewer が使う入口は、この口を対象ごとに呼ぶ代わりに、対象の全件を 1 回で受け取って種別と読む文書の一覧を返す `resolve_review_docs.py` である（§6.9）。この script が、上の口で種別を引き、`adr` を design として扱い、種別ごとの文書を `review_target_types.md` から読む。reviewer は対象ごとに script を呼ばず、一覧の文書をすべて読む。
- **`exclude` は適用しない:** 照合は `exclude` を適用しない。`exclude` はファイル収集の範囲を決めるものであり（`resolve_doc_structure.py` のファイル収集）、種別を決めるものではない。本リポジトリの設定は `exclude: [plan]` を持つので、適用すると計画書の種別が決まらない。
- **uxui は設定に区分を持たない:** UI を扱う文書は requirement または design の置き場にあるので、設定で大分類を得た後にファイルを読んで見分ける。
- **決まらない対象:** [REQ-027 FNC-308][req-027-fnc-308] の「全 target 種別に共通」の文書だけで見る。所見にもエラーにもしない。名前だけで target 種別を当てない。

#### target 種別ごとに読む文書 DLID-jwh82yyg7928

判定の手順と、種別ごとに上乗せする観点文書の対応は、`plugins/forge/docs/criteria/review_target_types.md` に置く（[REQ-027 FNC-307][req-027-fnc-307]・[FNC-308][req-027-fnc-308]）。同じ判定と対応を他の主体も使うので、置き場を 1 つにする。reviewer は、この文書の対応を次の 2 つの形で受け取る。

- **全 target 種別に共通の文書:** `reviewer.md` が、同文書の §2 が挙げる文書の写しを持つ。写しは原本から機械生成し（`.claude/skills/update-agent-norms/`）、原本との一致を lint が検査する。読むかどうかを reviewer の判断に任せないための構成である
- **種別ごとの文書:** `resolve_review_docs.py` が同文書の表から読み、対象ごとの一覧として返す（§6.9）。同文書の対応を script に写さない

- **書くもの:** 判定の手順（`adr` を design として扱うことを含む）と「種別ごとに上乗せする観点文書」、すべての種別に当てる共通の文書。種別ごとの内蔵規範・プロジェクト固有の規約・突き合わせる対象は、各観点文書が持つので写さない。
- **観点文書の置き場に置く理由:** 種別を判定する目的が、上乗せする観点文書を選ぶことだからである（[forge_document_type_roles.md][forge-document-type-roles]）。
- **参照の記法:** 内蔵文書は `${CLAUDE_PLUGIN_ROOT}/docs/` 配下の固定パスで直接参照する。プロジェクト固有の文書は依頼の `references` が運ぶ（[forge_doc_access_principle.md][forge-doc-access-principle]）。

#### 所見を渡す DLID-6jbtz4bz8ax6

すべての判断を確定させてから書き出す（[REQ-029 FNC-310][req-029-fnc-310]）。確定した所見を 1 件ずつ `reviewer_add_finding` へ渡す。`finding_id` は script が採るので、reviewer は渡さない。所見が無ければ 1 件も渡さない（[REQ-027 FNC-309][req-027-fnc-309]）。書き出し終えたら `reviewer_finish` を呼ぶ（所見が 0 件でも呼ぶ）。対象が読めないときは `reviewer_abort` を呼ぶ（エラー値は `target_unreadable` だけである。[REQ-027 FNC-315][req-027-fnc-315]）。

## 5. JSON DLID-ek3k12wtpgcr

### 5.1 置き場 DLID-h8dbr8frdfq0

```text
<project_root>/.temp/forge/review/
├── review_focus.txt
├── review_scope.txt
├── <roster_id>/
└── <review_id>/
    ├── review_request.json
    ├── 1/
    │   └── review_result.json
    └── 2/
        └── ...
```

置き場は、`review_id` と `round_number` から script が決める。AI は組み立てない。`review_id` は単位ごとに 1 つで、単位ごとに上の置き場がある。単位の一覧の置き場（`<roster_id>/`）が `.temp/forge/review/` の直下に並ぶ（[DES-066 §3.14][des-066-s3-14]）。依頼（`review_request.json`）は単位に 1 つ置き（[REQ-029 FNC-305][req-029-fnc-305]）、所見の結果（`review_result.json`）はラウンドごとに置く。結果は上書きしないので、ラウンドごとに分けても取り違えない。`focus` / `scope` の受け渡しファイル（`review_focus.txt`・`review_scope.txt`）は、`<review_id>/` の下ではなく、`.temp/forge/review/` の直下に置く（§6.1）。

### 5.2 依頼（`review_request.json`） DLID-c44w3621c3ve

構造は [REQ-029 DM-301][req-029-dm-301] が定める。1 つの単位に 1 つで、公開後は書き換えない（[REQ-029 FNC-305][req-029-fnc-305]）。依頼は対象の種別を持たない（[REQ-029 FNC-317][req-029-fnc-317]）。

| 書く                                      | 読む                                                                                   |
| ----------------------------------------- | -------------------------------------------------------------------------------------- |
| `publish_request.py`（公開時に 1 回だけ） | reviewer（パスを `resolve_review_path.py` から得て直接読む。毎ラウンド同じ依頼を読む） |

| フィールド | 型             | 必須             | 書く入力                                    |
| ---------- | -------------- | ---------------- | ------------------------------------------- |
| targets    | target の配列  | 必須（1 個以上） | `--paths…`（渡した順）                      |
| focus      | 文字列         | 任意             | `--focus-file`                              |
| scope      | 文字列         | 任意             | `--scope-file`                              |
| references | 絶対パスの配列 | 任意             | `--references…`（規範と、持ち分の関連文書） |

target は `paths`（絶対パスの配列）を持つ。`paths` はディレクトリを配下へ展開しない。

### 5.3 所見の結果（`review_result.json`） DLID-dxmkn50sg9df

構造は [REQ-029 DM-305][req-029-dm-305]（reviewer の結果）と [DM-302][req-029-dm-302]（finding）が定める。reviewer がラウンドごとに 1 つ書く。

| 書く                                                                                         | 読む                                                                                                                    |
| -------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------- |
| `append_result.py --kind findings`（所見の追記）、`seal_result.py --kind findings`（`exit`） | 本体は `resolve_units.py` が返したパスを直接読む（[DES-083 §4.2][des-083-s4-2]）。`append_result.py` も採番のために読む |

| フィールド | 型             | 必須             | 書く入力                                         |
| ---------- | -------------- | ---------------- | ------------------------------------------------ |
| findings   | finding の配列 | 必須（0 件あり） | 所見 1 件ずつの追記                              |
| exit       | 文字列         | 封緘後に持つ     | `seal_result.py` の `--exit`（省略すると `"0"`） |

finding は `finding_id`（`append_result.py` が採番）、`location`（`--location…`、1 個以上）、`body`（標準入力）を持つ。所見は severity を持たない（[REQ-029 DM-302][req-029-dm-302]）。

### 5.4 終了の値と成否 DLID-00ybm2nj7t3f

結果の `exit` と、結果の有無が、成否を表す（[REQ-029 FNC-311][req-029-fnc-311]）。読み出す script（`resolve_review_path.py`）が判定し、AI に判定させない。

| 結果 | `exit`   | 成否             | `resolve_review_path.py` の動作                 |
| ---- | -------- | ---------------- | ----------------------------------------------- |
| ある | `"0"`    | 正常             | パスを返す                                      |
| ある | エラー値 | エラー           | 失敗する。`errors` にエラー値を入れる           |
| ある | 無い     | 書けない異常終了 | 失敗する。`errors` に封緘されていない旨を入れる |
| 無い | —        | 書けない異常終了 | 失敗する。`errors` に結果が無い旨を入れる       |

エラー値の集合は閉じている。`seal_result.py` は、所見の結果に `"0"` と `target_unreadable` だけを受け付ける（[REQ-027 FNC-315][req-027-fnc-315]）。

### 5.5 `finding_id` DLID-a41tadb2jvsq

`finding_id` は script が採る。reviewer は ID を渡さない（[REQ-029 FNC-313][req-029-fnc-313]）。

- **次の番号:** その単位（`review_id`）に保持された全ラウンドの結果に現れる `finding_id` の最大値の次。どれにも無ければ `1`。採番のための状態を別に持たない。採番と書き込みは 1 回の操作なので、採った番号が書かれないまま残ることはない。単位ごとに `review_id` が別なので、番号は単位の間で重なる。単位をまたぐ識別は `review_id` との組で行う（[DES-066 §3.16][des-066-s3-16]）。

## 6. script DLID-674fb63dr76c

### 6.1 共通の約束 DLID-jmxtvwpmaq9a

script は `plugins/forge/scripts/review/` に置く。基本の script が処理を持ち、ラッパーは呼ぶ主体から決定論的に決まるオプションを固定して基本の script を呼ぶだけである（§6.6）。AI が判断して決める値（`disposition`、位置、確信度など）は、ラッパーに畳まず引数として渡す。

- **引数:** `<project_root> <review_id> <round_number>` の順に、位置引数で渡す。持たない script は右から省く（`publish_request.py` は `<project_root>` だけ）。プロジェクトルートは、定義のコマンド行に書いた `${CLAUDE_PROJECT_DIR}` が置換されたものを渡す（[REQ-029 FNC-314][req-029-fnc-314]）。script ファイルの中にプレースホルダは書かない（置換するのはスキル機構であり、script ファイルは機構を通らない）。
- **標準出力:** 成功時は JSON object を 1 つ出力する。返す値が無ければ `{}`。失敗時は終了コード `1` と、自然文の日本語の配列 `errors` を持つ JSON object。引数の誤りは終了コード `2`（`argparse` が返す）。`3` 以上は使わない（[plugin_script_error_output_rules.md][plugin-script-error-output-rules]）。
- **標準入力:** 自由記述は標準入力の全体を 1 つの値として、加工せずに受け取る。値の内容を理由に拒まない（[REQ-029 FNC-304][req-029-fnc-304]）。`focus` / `scope` だけは、2 つの自由記述を 1 回の操作で渡すため、本体が Write ツールで `<project_root>/.temp/forge/review/review_focus.txt`・`review_scope.txt` に書いたファイルで受け取る。`publish_request.py` は読むだけで削除しない（1 つのファイルを全単位の依頼へ渡すため。削除は、全単位の公開に成功したときに `publish_units.py` が行う。[DES-066 §3.17][des-066-s3-17] D-7）（[plugin_implementation_guidelines.md][plugin-implementation-guidelines] の一時ファイルの節）。
- **書き込み:** JSON は、同じディレクトリの一時ファイルへ書いてから置き換える。読み手が途中の状態を読まない。文字コードは UTF-8 とする。
- **絶対パス:** 依頼と結果が持つパスと位置は、すべて絶対パスである（[REQ-029 DM-304][req-029-dm-304]）。
- **共通の部品:** 上の約束を実現する部品（JSON の出力、失敗の返し方、一時ファイルを経由した公開、絶対パスの検査）は、`plugins/forge/scripts/review/review_common.py` に 1 つだけ置き、各 script が import する。script ごとに複製しない。後続の script が必要とする部品は、必要になったときにここへ足す。

### 6.2 `publish_request.py` DLID-dbnvsvhm5ftr

**責務:** 依頼を組み立てて公開し、`review_id` とラウンド 1 を作る（[REQ-029 FNC-302][req-029-fnc-302]・[FNC-303][req-029-fnc-303]・[FNC-305][req-029-fnc-305]・[FNC-317][req-029-fnc-317]、[DM-301][req-029-dm-301]）。

| 入力                                                                                                        | 出力                                                                                                |
| ----------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------- |
| `<project_root>`、`--paths P…`（1 つ以上。渡した順）、`--references R…`、`--focus-file F`、`--scope-file S` | 書く: `review_request.json`、ラウンド `1` の置き場。標準出力: `{"review_id": …, "round_number": 1}` |

**動作**

1. `--paths` を 1 つの target（`{"paths": […]}`）として `targets` に置く。`--paths` の順を保つ。`paths` は展開しない。
2. `--references` は、正規化して重複を除く（最初に現れた順序を保つ）。
3. `--focus-file` と `--scope-file` があれば、内容をそのまま `focus`・`scope` に置く。無ければ、そのキーを持たない。
4. `review_id` を生成する。他のレビューと衝突しない不透明な値（UUID の 16 進表記）とし、意味を読み取らせない。`<review_id>/` を新規に作る。既に存在すれば、別の値で作り直す。
5. `review_request.json` を書いて公開し、`1/` を作る。

`--focus-file`・`--scope-file` のファイルは、成功しても失敗しても削除しない。複数の依頼が同じファイルを取り込むため、削除は呼び出し元が行う。

**エラー（終了コード 1）:** target が 1 つも無い。`--paths`・`--references` に絶対パスでないものがある。`--focus-file`・`--scope-file` が読めない。書き込みに失敗した。失敗したときは、作りかけの `<review_id>/` を残さない。

### 6.3 `append_result.py` DLID-dvrryerg0thv

**責務:** 結果へ 1 件追記する。`finding_id` を採る（[REQ-029 FNC-310][req-029-fnc-310]・[FNC-313][req-029-fnc-313]、[DM-302][req-029-dm-302]）。

`--kind` が追記先の結果を決める。本節は `--kind findings` を定める。

| 入力                                                                                                                    | 出力                                            |
| ----------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------- |
| `<project_root> <review_id> <round_number> --kind findings`。読む: 全ラウンドの結果（採番のため）。標準入力: 所見の本文 | 書く: 所見の結果。標準出力: `{"finding_id": n}` |

**共通の動作:** ラウンドの置き場が実在することを確かめる。追記先の結果が封緘済み（`exit` を持つ）なら失敗する。追記は、ファイルが無ければ空の配列から始める。次の `finding_id` は、§5.5 のとおり導く。

#### `--kind findings` DLID-hkn9n0bhnn6k

| 引数            | 内容                                                                                     |
| --------------- | ---------------------------------------------------------------------------------------- |
| `--location L…` | 1 個以上。所見の位置（[REQ-029 DM-304][req-029-dm-304]）。渡された順に保持し、解釈しない |
| 標準入力        | 所見の本文                                                                               |

**動作:** 次の `finding_id` を採り、`{"finding_id", "location", "body"}` を `findings` へ追記する。

**エラー:** 封緘済み。本文が空。`--location` が無い（引数の誤り。終了コード 2）。

### 6.4 `seal_result.py` DLID-5n1rqmnpb5gq

**責務:** 結果を封緘する（[REQ-029 FNC-311][req-029-fnc-311]、[REQ-027 FNC-315][req-027-fnc-315]）。

| 入力                                                                                        | 出力                                |
| ------------------------------------------------------------------------------------------- | ----------------------------------- |
| `<project_root> <review_id> <round_number> --kind findings`、`--exit V`（省略すると `"0"`） | 書く: 結果の `exit`。標準出力: `{}` |

**動作**

1. `--exit` の値が、`"0"` または `target_unreadable` であることを確かめる。含まなければ引数の誤りとする（終了コード 2）。
2. 結果が無ければ、`findings` が空配列の結果を作る（0 件のときも `exit` を書けるようにする）。
3. `exit` を書く。

**エラー（終了コード 1）:** 既に封緘済み。

### 6.5 `resolve_review_path.py` DLID-0fqp5q41k524

**責務:** 読み出せる状態かを判定し、絶対パスを返す。JSON 本文は返さない（[REQ-029 FNC-302][req-029-fnc-302]・[FNC-311][req-029-fnc-311]）。

| 入力                                                                                         | 出力                                                           |
| -------------------------------------------------------------------------------------------- | -------------------------------------------------------------- |
| `<project_root> <review_id> <round_number> --kind request\|findings`。読む: 依頼、所見の結果 | 標準出力: `{"path": …}`。正常でなければ失敗し、`errors` に理由 |

**動作**

| `--kind`   | 判定                                                                                 |
| ---------- | ------------------------------------------------------------------------------------ |
| `request`  | `<review_id>/` と `<round_number>/` が実在し、`review_request.json` が公開されている |
| `findings` | `review_result.json` の状態を §5.4 の表で判定する                                    |

**エラー（終了コード 1）:** `review_id` が保持されていない。ラウンドが無い。依頼が公開されていない。結果が無い。`exit` が無い。`exit` が `"0"` でない（値を `errors` に入れる）。

### 6.6 ラッパー DLID-ay2jzjm585n9

ラッパーは、呼ぶ主体から決定論的に決まるオプションを固定して、基本の script を呼ぶ。処理を持たず、標準出力と終了コードをそのまま返す。受け取る引数は、基本の script の引数から、固定したオプションを除いたものである。

| 主体     | ラッパー                      | 呼ぶもの                                                                                                                             |
| -------- | ----------------------------- | ------------------------------------------------------------------------------------------------------------------------------------ |
| reviewer | `reviewer_resolve_request.py` | `resolve_review_path.py --kind request`                                                                                              |
| reviewer | `reviewer_add_finding.py`     | `append_result.py --kind findings`                                                                                                   |
| reviewer | `reviewer_finish.py`          | `seal_result.py --kind findings`                                                                                                     |
| reviewer | `reviewer_abort.py`           | `seal_result.py --kind findings --exit target_unreadable`（エラー値が 1 つだけなので固定できる。[REQ-027 FNC-315][req-027-fnc-315]） |

本体は、決定論的なオプションを持たない基本の script（`publish_request.py`）を直接呼ばない。単位ごとの依頼の公開は `publish_units.py` が呼ぶ（§4.1）。reviewer の定義には、所見以外を書く口が現れない。

### 6.7 `resolve_review_backend.py`（改修） DLID-07a0g1j2wgwg

**責務:** 使う reviewer（バックエンド）の候補と、候補ごとの `retains_context` を返す（[REQ-029 FNC-316][req-029-fnc-316]）。置き場は `plugins/forge/skills/review/scripts/`。

既存の契約（`--backend`、`--project-root`、終了コード `0` / `20`、`status`・`mode`・`order`・`source`）は変えない。次を足す。

| 項目   | 内容                                                                                                                                                                           |
| ------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| 出力   | 成功時の JSON に `retains_context`（候補名 → 真偽値のオブジェクト）を加える。値は本 script が持つ表（現在は `agent-review` が `false`）から引く                                |
| エラー | `order` の候補に、値の宣言が無い名前があるとき、終了コード `20`、`reason_code` は `backend_undeclared`。値を補わない。`message` に指定された値そのものを載せない（既存の方針） |

### 6.8 `resolve_doc_structure.py`（改修） DLID-skkwxaxav9q2

**責務:** パスを 1 つ受け取り、`.doc_structure.yaml` の宣言から種別を返す（[REQ-027 FNC-307][req-027-fnc-307]）。置き場は `plugins/forge/scripts/doc_structure/`。`resolve_review_docs.py`（§6.9）が使う。

既存の契約（`--type` / `--features` / `--doc-type` / `--version` の排他の指定、`--project-root`、`--doc-structure`、`--category`、`status`、終了コード）は変えない。次を足す。

| 項目   | 内容                                                                                                                                                                                                                                                                                                                                                       |
| ------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 入力   | `--match-path PATH`。既存の排他の指定に並べる。`PATH` は絶対パス、またはプロジェクトルートからの相対パス。`--category`（省略すると `specs`）と `--project-root` を使う                                                                                                                                                                                     |
| 動作   | `PATH` をプロジェクトルートからの相対パスにし、`--feature-of` と同じ照合（`_find_entry`。ディレクトリのセグメントをパターンだけで照合し、ファイルシステムを見ない）で `doc_types_map` を引く。ディスクに無いパス（削除されたファイル）にも同じ規則で答える。`exclude` は適用しない。プロジェクトルートの外のパスには、種別を返さない                       |
| 違い   | `--feature-of` は、宣言に合わないパス・プロジェクトルート外のパス・feature を求められないキーに当たったパスをエラーにする。`--match-path` は種別だけを求めるので、いずれもエラーにせず `doc_type` を `null`（feature を求められないキーでは、宣言の種別）とする。reviewer は「決まらない」を所見にもエラーにもしない（[REQ-027 FNC-307][req-027-fnc-307]） |
| 出力   | `{"status": "ok", "category": …, "path": <相対パス>, "doc_type": <宣言された doc_type。"design" \| "plan" \| "requirement" \| "adr" \| "glossary" 等> \| null}`。宣言に合わないパスは `null`                                                                                                                                                               |
| エラー | `.doc_structure.yaml` が無い、または不正なときは、既存と同じ（`status: error`、終了コード 1）                                                                                                                                                                                                                                                              |

### 6.9 `resolve_review_docs.py` dl-bjp7y5

**責務:** 対象の全件を 1 回で受け取り、対象ごとの target 種別と、読む文書の一覧を返す（[REQ-027 FNC-307][req-027-fnc-307]・[FNC-308][req-027-fnc-308]）。置き場は `plugins/forge/scripts/review/`。reviewer と evaluator が呼ぶ。

| 項目   | 内容                                                                                                                                                                                                                                                                                                                                                                           |
| ------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| 入力   | 第 1 引数にプロジェクトルート（絶対パス）、`--paths` に対象のパス（1 個以上。絶対パス、またはプロジェクトルートからの相対パス）                                                                                                                                                                                                                                                |
| 動作   | 対象ごとに、§6.8 の照合で種別（宣言の値）を引く。`adr` は design、`plan` は plan、`requirement` は requirement とする。種別が決まらない対象は `undetermined`（ソースコードか否かは reviewer がファイルを読んで見分ける）、それ以外の宣言（`glossary` 等）は `none`（共通の文書だけで見る）とする。種別ごとの文書と共通の文書は、`criteria/review_target_types.md` の表から読む |
| 出力   | `common`（全 target 種別に共通の文書）、`items`（対象ごとの `path`・`doc_type`・`kind`・`docs`）、`conditional`（ファイルを読んで見分けた結果で上乗せする文書。`uxui`・`code`。該当する対象が無いものは持たない）、`read`（必ず読む文書。`common` と `items` の `docs` の和集合）。文書はすべて絶対パス                                                                        |
| エラー | `review_target_types.md` が挙げる文書や参照の定義が無い、種別ごとの文書を読み取れない、`.doc_structure.yaml` が無い・不正、プロジェクトルートが実在しないとき、終了コード 1 と `errors`                                                                                                                                                                                        |

対応を script に持たず `review_target_types.md` から読むのは、対応の置き場を 1 つに保つためである。reviewer と evaluator に、対象ごとの呼び出しや相対リンクの辿りを求めないために、全件を 1 回で渡す。

## 7. テスト設計 DLID-hbc58a2a8q8a

**単体テスト対象**

対象は、基本の script のうち本書が定めるもの（`publish_request.py`・`append_result.py`・`seal_result.py`・`resolve_review_path.py`）、reviewer のラッパー、改修する 2 本である。それぞれ、§6 の責務・入出力・動作・エラーを確かめる。全体として、次を確かめる。

- 標準出力が JSON object であり、成果物の本文を含まないこと。失敗が終了コード `1` と `errors` であること。作業ディレクトリを変えても、同じパスが得られること。
- `review_common.py`: JSON が `ensure_ascii` なしで 1 行に出力されること。失敗が終了コード `1` と `errors` の配列で返ること。公開が 1 回の操作であり、失敗したときに一時ファイルを残さないこと。絶対パスでない値だけが検出されること。
- `publish_request.py`: `--paths` が、渡した順のまま `targets` の `paths` になること。`paths` のディレクトリが展開されないこと。絶対パスでない `--paths`・`--references` が拒まれること。`--references` の重複が除かれること。`focus` / `scope` の値が、改行・引用符・バッククォート・非 ASCII を含めて同一に保持されること。`--focus-file`・`--scope-file` のファイルが、成功時も失敗時も削除されないこと。公開前は読み出せず、公開後は書き換えられないこと。
- `append_result.py` / `seal_result.py`: `finding_id` が 1 つのレビューで連番になること（第 2 ラウンド以降、reviewer が 0 件のラウンドを挟んだ場合を含む）。封緘後の追記が拒まれること。0 件でも空配列の結果が作られること。エラー値の集合が閉じていること。
- `resolve_review_path.py`: 正常でない結果（エラー値、`exit` が無い、結果が無い）で失敗し、`errors` に理由が入ること。
- ラッパー: `reviewer_*` が、所見以外に書けないこと。
- `resolve_doc_structure.py`（改修分）: 宣言するパターンに合うパスへ種別を返し、`exclude: [plan]` の設定でも計画書に `plan` を返すこと。ディスクに無いパス（削除されたファイル）にも種別を返すこと。`--feature-of` が成功するパスでは、同じ種別を返すこと。feature を求められないキー（`**` が複数・一部だけの glob）でも、種別は宣言から決まること。
- `resolve_review_docs.py`: 種別の判定（`adr` は design、宣言に合わないパスは `undetermined`、`glossary` 等は `none`）、種別ごとの文書が `review_target_types.md` の表から得られること、`read` が重複なしの和集合であること、`conditional` が該当する対象があるときだけ現れること、参照の定義や文書が無いとき失敗すること。
- `resolve_review_backend.py`（改修分）: 候補ごとに `retains_context` を返し、値を持たない名前で失敗すること。

**契約テスト対象**（定義に書かれた呼び方を、実際の script で実行して確かめる）

- `reviewer.md` が持つ script の呼び方が、§6.6 のラッパーと `resolve_review_docs.py` の実際の引数と一致すること。

**lint 対象**（定義の文面を見る。script は実行しない）

- `reviewer.md` に、reviewer 以外の主体のラッパー（`evaluator_*`・`body_*`）が現れないこと。
- `criteria/review_target_types.md` が、[REQ-027 FNC-308][req-027-fnc-308] の全 target 種別と、種別ごとに上乗せする観点文書、全 target 種別に共通の文書を持つこと。
- `reviewer.md` が、対象の全件を `resolve_review_docs.py` に渡し、一覧の文書をすべて読む指示を持つこと。
- `reviewer.md` と `evaluator.md` の共通の規範の写しが、原本から生成した結果と一致すること（`lint_agent_norms_freshness.py`）。

**統合テスト対象**

- `targets` の `paths` で、`review_id` の生成から、依頼の公開、パスによる JSON の直接読み出し、所見の書き出しと封緘までが成立すること。
- reviewer が `target_unreadable` で終えたとき、`resolve_review_path.py` が失敗し、`errors` にエラー値が入ること。
- reviewer が書き出さずに終えたとき、`resolve_review_path.py` が失敗すること。

[req-029]: ../requirements/REQ-029_review_exchange.md "c0550380036d DLID-5vrs9fnet7de"
[req-027]: ../requirements/REQ-027_reviewer.md "69ef48e23cc0 DLID-y42g1frxwkf5"
[des-066]: ../../forge/design/DES-066_review_body_design.md "5e005e953f6d DLID-2becz9x7x407"
[forge-document-type-roles]: ../../../rules/forge_document_type_roles.md "7b634212b043 DLID-mmxpd4dms815"
[forge-doc-access-principle]: ../../../rules/forge_doc_access_principle.md "7e771d33863e DLID-1t0vpykg6nq6"
[plugin-script-error-output-rules]: ../../../rules/plugin_script_error_output_rules.md "f1c5b6752ce7 DLID-fz66nns8q521"
[plugin-implementation-guidelines]: ../../../rules/plugin_implementation_guidelines.md "231d1a822305 DLID-jzs5n6cre1jh"
[req-029-fnc-302]: ../requirements/REQ-029_review_exchange.md#fnc-302-入力は-review_id-と-round_number-で受け渡す-mandatory-dlid-tgyfygv11b5m "3104bfe27f80 DLID-tgyfygv11b5m"
[req-029-fnc-303]: ../requirements/REQ-029_review_exchange.md#fnc-303-入力は-script-が組み立てる-mandatory-dlid-h1phx6rya2yd "9eb83dba5067 DLID-h1phx6rya2yd"
[req-029-fnc-312]: ../requirements/REQ-029_review_exchange.md#fnc-312-本体はレビューを進行させる-dlid-yet8ka1bmhgx "d148424617de DLID-yet8ka1bmhgx"
[des-083-s3]: DES-083_evaluator_perspective_design.md#3-クラス図-dlid-ybezw5b732bv "2fe1a63d2e8b DLID-ybezw5b732bv"
[des-083-s4-2]: DES-083_evaluator_perspective_design.md#42-本体所見と評価を扱う仕事-dlid-dd5jby3vryxp "c7dce50d8f47 DLID-dd5jby3vryxp"
[req-029-fnc-314]: ../requirements/REQ-029_review_exchange.md#fnc-314-扱いと呼び方はそれぞれの定義が持つ-dlid-h9m7w3pfay3q "5d53053e6439 DLID-h9m7w3pfay3q"
[des-066-s3-15]: ../../forge/design/DES-066_review_body_design.md#315-新設-script-の契約-dl-gk2qpt "cec8bf42df89 dl-gk2qpt"
[req-029-fnc-316]: ../requirements/REQ-029_review_exchange.md#fnc-316-本体は-retains_context-を得て分岐する-dlid-ev812da28dh4 "160c24cd1ce8 DLID-ev812da28dh4"
[req-029-fnc-304]: ../requirements/REQ-029_review_exchange.md#fnc-304-値は変形せずに受け渡される-dlid-q0ssnejpxx6r "9c05552ab656 DLID-q0ssnejpxx6r"
[req-029-fnc-402]: ../requirements/REQ-029_review_exchange.md#fnc-402-対象のファイルを持ち分にまとめ持ち分と関連文書の単位を作る-dl-n8abzy "614d9d343127 dl-n8abzy"
[req-029-fnc-408]: ../requirements/REQ-029_review_exchange.md#fnc-408-全対象がどこかの単位の持ち分になることをscript-が検証する-dl-rsrve1 "79c806828a52 dl-rsrve1"
[des-066-s3-12]: ../../forge/design/DES-066_review_body_design.md#312-単位の編成と実行-dl-j5avhh "9518b7ef1ef4 dl-j5avhh"
[req-013-fnc-1318]: ../../forge/requirements/REQ-013_review_policy.md#fnc-1318-レビューバックエンド軸backend-dlid-rg6pyvdzt9z1 "a1f5d2fb532f DLID-rg6pyvdzt9z1"
[req-027-fnc-301]: ../requirements/REQ-027_reviewer.md#fnc-301-reviewer-の定義が持つ中身-dlid-2qvrx06zm1vg "15118cd451ab DLID-2qvrx06zm1vg"
[des-066-s3-4]: ../../forge/design/DES-066_review_body_design.md#34-対象の列挙と持ち分-critical-dlid-gqsp73zkpe1s "262e8679cfc1 DLID-gqsp73zkpe1s"
[req-027-fnc-306]: ../requirements/REQ-027_reviewer.md#fnc-306-対象を読む-dlid-v2m03ahq2mbc "4f370ad496bd DLID-v2m03ahq2mbc"
[req-027-fnc-307]: ../requirements/REQ-027_reviewer.md#fnc-307-対象ごとに-target-種別を判定する-dlid-e5f36xyzh6me "db35b81c6580 DLID-e5f36xyzh6me"
[req-027-fnc-308]: ../requirements/REQ-027_reviewer.md#fnc-308-target-種別ごとに扱う文書-dlid-61hb0xx1e7p1 "0d86930be03f DLID-61hb0xx1e7p1"
[req-029-fnc-310]: ../requirements/REQ-029_review_exchange.md#fnc-310-書き出しは判断を確定させた後に行う-dlid-x4jjtafe7tcd "d7b063c8cf40 DLID-x4jjtafe7tcd"
[req-027-fnc-309]: ../requirements/REQ-027_reviewer.md#fnc-309-reviewer-が所見として返すもの-dlid-15zpka7ar2n2 "0d3afdb98f6a DLID-15zpka7ar2n2"
[req-027-fnc-315]: ../requirements/REQ-027_reviewer.md#fnc-315-reviewer-が挙げるエラー値-dlid-38bnbha783nq "1c8896c57ba2 DLID-38bnbha783nq"
[des-066-s3-14]: ../../forge/design/DES-066_review_body_design.md#314-単位の一覧と共有データ-dl-xsvf1x "ae4dd63eb8ea dl-xsvf1x"
[req-029-fnc-305]: ../requirements/REQ-029_review_exchange.md#fnc-305-依頼はレビューの間変えない-dlid-exx76kevyb9g "4b36826e2a3e DLID-exx76kevyb9g"
[des-066-s3-13]: ../../forge/design/DES-066_review_body_design.md#313-単位の編成の規則-dl-cg0n0a "cedaf48d8934 dl-cg0n0a"
[req-029-dm-302]: ../requirements/REQ-029_review_exchange.md#dm-302-finding-の構成-dlid-ef3qz6ph0ewg "d5116b9d5f98 DLID-ef3qz6ph0ewg"
[req-029-fnc-403]: ../requirements/REQ-029_review_exchange.md#fnc-403-関連は文書は意味の検索でコードは構造で求める-dl-mtw257 "c4bf10076cb0 dl-mtw257"
[req-029-fnc-404]: ../requirements/REQ-029_review_exchange.md#fnc-404-大きい単位は持ち分を毎回残して関連文書を割る-dl-st1r9x "ffebb06d5c0e dl-st1r9x"
[req-029-dm-301]: ../requirements/REQ-029_review_exchange.md#dm-301-依頼の構成-dlid-vkhhnwm47d31 "a93bfc7803d4 DLID-vkhhnwm47d31"
[req-029-dm-305]: ../requirements/REQ-029_review_exchange.md#dm-305-結果の構成-dlid-egkqafq162sq "0992ad7ad9cb DLID-egkqafq162sq"
[req-029-fnc-311]: ../requirements/REQ-029_review_exchange.md#fnc-311-終了の値で結果の成否を表す-mandatory-dlid-54wxyg89kwrs "1ae5ca2b9e8e DLID-54wxyg89kwrs"
[req-029-fnc-313]: ../requirements/REQ-029_review_exchange.md#fnc-313-finding_id-は-script-が採番する-dlid-q8epb0ynrd23 "25922c07d3ff DLID-q8epb0ynrd23"
[des-066-s3-16]: ../../forge/design/DES-066_review_body_design.md#316-評価の統合-dl-89vqzr "2e0ec0c8d6df dl-89vqzr"
[des-066-s3-17]: ../../forge/design/DES-066_review_body_design.md#317-設計上の判断-dl-dr3scs "729429b4e130 dl-dr3scs"
[req-029-dm-304]: ../requirements/REQ-029_review_exchange.md#dm-304-パスと位置の表記-dlid-q588mmgw86pw "12551215c820 DLID-q588mmgw86pw"
[req-029-fnc-317]: ../requirements/REQ-029_review_exchange.md#fnc-317-依頼は対象の種別を載せない-dlid-yf6ggq88393d "676eb4c33637 DLID-yf6ggq88393d"
