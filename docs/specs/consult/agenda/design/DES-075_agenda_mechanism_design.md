---
doc_link_id: DLID-vyz6fzhdfk3a
---

# DES-075 agenda 機構 設計書 DLID-3zd2m1y0wq5m

## 1. 概要 DLID-asm2r76v348f

<!-- satisfies: DLID-anc8xcrd30b5(01c72b) -->

agenda 機構は、CLI で渡された議題項目の**記録・状態遷移判定・表示生成**を担う。本文書はデータ保存層を扱う。表示層との境界は §8 を参照。

現在の `review` は段階的提示を同じ会話で `consult` へ委譲し、提示状態は会話にだけ持つ（[DES-101 採否で渡すもの][dl-bxh8bp]）。`consult brief` の要旨・推奨案の記録は提示状態ではなく、agenda の記録でもない。対話の用途の HTML 生成設計も [DES-078 未確定事項][DLID-3px7cfx6a0ne] で未確定であり、本機構への接続は前提としない。

保存形式は、構文自体が値の境界を持つ JSON（標準ライブラリ `json` のみ）を採用する。PyYAML は外部依存のため採らず、TOML は標準ライブラリで書き込みができないため採らない。

## 2. アーキテクチャ概要 DLID-t0rx0x4p1spy

<!-- satisfies: DLID-w1fwjdysx0yb(907b81) -->

```mermaid
flowchart TB
    Caller["CLI の呼び出し側"]
    Wrapper["agenda_wrapper.py<br/>(入力境界)"]
    Store["agenda_store.py<br/>(データ保存層)"]
    Render["agenda_render.py<br/>(表示層)"]
    JSON["agenda.json<br/>(記録実体)"]
    HTML["agenda.html<br/>(提示・生成物)"]

    Caller -->|"CLI 呼び出し<br/>(start / record / pending / next / finish)"| Wrapper
    Wrapper -->|"関数呼び出し<br/>(record は1回に1値)"| Store
    Store -->|"読み書き"| JSON
    Store -->|"書き込み成功後に自動呼び出し"| Render
    Render -->|"読み取りのみ"| JSON
    Render -->|"生成"| HTML
```

- **依存方向は一方向**: 呼び出し側 → `agenda_wrapper` → `agenda_store`。`agenda_wrapper` が置き場・`config`・入力の入れ物を解決し、`agenda_store` は呼び出し元を判定せず、その値を引数で受け取る
- **`agenda_store` の書き込み系操作は完了後に `agenda_render` を自動的に呼ぶ**（§8.1）。呼び出し側が明示的に再描画を要求する経路は持たない
- **`agenda_render` は `agenda_store` の内部構造に依存しない**: 両者は `agenda.json` というデータ契約のみを共有する（スキーマは §4 で固定）。`agenda_store` は `agenda_render` を呼び出す（サブプロセスまたは関数呼び出し）が、`agenda_render` は `agenda_store` の内部 API を一切参照せず、独立して直接呼び出すことも妨げない

## 3. モジュール設計 DLID-ce5w7w9xbz9p

### 3.1 モジュール一覧 DLID-64pxgpdexpzh

| モジュール                                       | 責務                                                                                                                                                                                                                                            | 依存                                                                                                    |
| ------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------- |
| `plugins/forge/scripts/agenda/agenda_wrapper.py` | AI からの唯一の入力境界。起点から絶対パスと `config` を解決し、標準入力から受けた値を `agenda_store.py` の関数へ渡す                                                                                                                            | 標準ライブラリのみ。`agenda_store.py` を呼び出す                                                        |
| `plugins/forge/scripts/agenda/agenda_store.py`   | 記録の CRUD・状態遷移の可否判定・構造判定の必須化（[REQ-019 個別処理の前に構造の妥当性を判定する][DLID-5x3m6k1g1tct]）・変更情報の保持（[REQ-019 変更情報の保持][DLID-xztk84b3dz1y]）・書き込み成功後の `agenda_render.py` 自動呼び出し（§8.1） | 標準ライブラリのみ（`json`）。`agenda_schema.py`（§5.1 の状態遷移契約）と `agenda_render.py` を呼び出す |
| `plugins/forge/scripts/agenda/agenda_render.py`  | `agenda.json` から表示を生成する（詳細設計は [DES-077][des-077]）                                                                                                                                                                               | 標準ライブラリのみ（`html`）。`agenda_store.py` から呼ばれるが、それに依存しない（独立実行も可能）      |
| `plugins/forge/scripts/agenda/agenda_schema.py`  | 状態遷移の受理条件と決着述語の定義（`plan_contract.py` と同型の契約モジュール）                                                                                                                                                                 | なし                                                                                                    |
| `plugins/forge/scripts/agenda/__init__.py`       | パッケージマーカー（`plan/__init__.py` と同型）                                                                                                                                                                                                 | なし                                                                                                    |

いずれも `plugins/forge/scripts/` 直下の既存パターン（`doc_backend/`・`doc_structure/`・`plan/`・`review/`）に倣い、特定の SKILL の内部に置かない。

### 3.2 クラス図 DLID-c9ves6s5g96q

<!-- satisfies: DLID-w1fwjdysx0yb(907b81) -->

```mermaid
classDiagram
    class AgendaRecord {
        +content_version: int
        +config: Config
        +structural_judgment: StructuralJudgment | None
        +items: list~Item~
    }
    class Config {
        +identity: str
        +item_fields: list~str~
        +severity_field: str | None
    }
    class Item {
        +id: str
        +title: str | None
        +fields: dict
        +problem: str
        +background: str
        +essence: str
        +recommendation: str
        +decision: Decision | None
        +last_changed_fields: list~str~
    }
    class Decision {
        +by: str
        +outcome: str
        +reason: str
    }
    class StructuralJudgment {
        +recorded: bool
        +note: str | None
    }
    AgendaRecord --> Config
    AgendaRecord --> Item
    AgendaRecord --> StructuralJudgment
    Item --> Decision
```

`fields` は呼び出し側が定義する項目属性をまとめて保持する。CLI の `--origin review` では `config.item_fields` は空で、重大度は項目の直下に置く。記録は独立した状態語彙や `status` フィールドを持たず、`decision.by`・`decision.outcome`・`decision.reason` の 3 値がすべて非空かで決着を判定する（§4「状態の表現」）。

`start`（新規開始）と `record`（判断の記録）は**アクションの種類**による分離である（§6）。`record` はさらに 3 つの形（構造判断を記す／既存項目へ値を 1 つ加える／新規項目を足す）を持ち、新規項目が生まれるのは 3 形目だけである。存在しない `id` を指した呼び出しは拒否する——存在しなければ追加する upsert 意味論は、`id` の打ち間違いを黙って新規項目に変える経路になるため採らない。項目の識別子は agenda が採番するので、呼び出し側が `id` を作る場面自体が無い（§3.2）。

**本図に `agenda_wrapper.py`・`agenda_store.py`・`agenda_render.py`・`agenda_schema.py` を含めない**: いずれも UML クラスとして設計されたコンポーネントではなく、関数群として実装されている（`agenda_wrapper.py` は CLI 入力を対応する store 関数へ振り分け、`agenda_store.py` は `start()` と 3 形の `record` 関数を持ち、[DES-077][des-077] の表示層は `agenda_render.py` モジュールの関数群、状態遷移契約は `agenda_schema.py` の `required_fields_for()`/`validate()` 関数）。本図（データ構造のクラス図）が表すのは `agenda.json` のスキーマであり、`AgendaRecord`/`Config`/`Item`/`Decision` はこのデータ構造（実装では入れ子の dict）を表す。各モジュールがこのスキーマを読み書きする関係は §2 のアーキテクチャ図・§3.1 のモジュール一覧が既に示しており、本図で重複して表現しない。

**`content_version` のインクリメント対象**: `agenda_store.py` の `start`・`record`（いずれも `items`・`structural_judgment` という「本文」を変える操作）は書き込み時に `content_version` を 1 増やす。「対話中の項目」を軽量に示す仕組み（旧 `current_item_id`/`set-current`）は廃止した——[REQ-019][req-019]はこの機構を要求しておらず、人間は生きた対話そのものから「今何を話しているか」を把握でき、別途表示層へ伝える必要がない（設計判断。要件文書自体は変更していない）。

**`Decision` が持つ役割**: `Decision`（`by`・`outcome`・`reason`）は、項目について誰が何をなぜ決めたかを保持する。実際に判断が下されたかは呼び出し側が確かめる。agenda は受理条件を検査するが、判断の妥当性は判定しない。

外部から与えられた指摘（レビュー所見等）を検証するのは、指摘を渡す側（レビューでは、対象を実際に読んで確かめるレビュー本体）であり、agenda 機構はこの検証結果を別途構造化データとして保持しない（agenda は record（`background`/`essence`/`decision`）の形式のみを扱う汎用機構であり、review 固有の検証プロセスを機構側のスキーマへ複製しない）。検証記録の欄を持たせて形式だけを検査しても、検証が本物かを判定できず、渡す側の実質的な検証と重複する。

## 4. データ設計（スキーマ） DLID-k0e7merjnkkq

`agenda.json` のトップレベル構造。`fields`（呼び出し側固有の項目属性。例: `severity`）は agenda 側が意味を解釈しない値としてそのまま格納する（[REQ-019 呼び出し側からの受け取り方][DLID-w1fwjdysx0yb]）。

§6.2 は agenda の呼び出し契約を示す。そこで受け取る値は、`consult brief` の記録のスキーマとは別である（§1）。

```json
{
  "content_version": 3,
  "config": {
    "identity": "20260819-agenda-design",
    "item_fields": [],
    "severity_field": "severity"
  },
  "structural_judgment": {
    "recorded": true,
    "note": "同型の指摘は無い。個別の食い違いに留まる"
  },
  "items": [
    {
      "id": "01",
      "title": "<短い名前>",
      "fields": {},
      "severity": "critical",
      "problem": "...",
      "background": "...",
      "essence": "...",
      "recommendation": "...",
      "decision": { "by": "human", "outcome": "adopt", "reason": "..." },
      "last_changed_fields": ["decision.reason"]
    }
  ]
}
```

| フィールド                    | 意味                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               | 対応する要件 |
| ----------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------ |
| `content_version`             | `agenda_store.py` が書き込みごとにインクリメントする整数。比較が確実な整数を使う（タイムスタンプではない）                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         | —            |
| `config.identity`             | 記録の識別名。`agenda_store.py` が `path` の親ディレクトリ名から導出する。CLI の固定パスでは `review` になる（§7）。呼び出し側は `identity` を渡さない                                                                                                                                                                                                                                                                                                                                                                                                                                             | —            |
| `config.item_fields`          | 呼び出し側が `items[].fields` に含める属性キーの一覧（agenda 側は意味を解釈しない）                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                | —            |
| `config.severity_field`       | 重大度を引くキー名。重大度バッジの表示と値の探索順は [DES-077 重大度の表し方][DLID-h3hyw6q2h0k3] が定める。値の意味は解釈しない                                                                                                                                                                                                                                                                                                                                                                                                                                                                    | —            |
| `structural_judgment`         | 構造判定の結果。**個別項目の状態遷移が起きる前に、このフィールドが埋まっていなければならない**。呼び出し側が専用の `record` 呼び出し（§6）で渡すのは `note` の 1 値だけであり、`recorded`（bool）は `agenda_store.py` がその非空値を受理したときに `true` として書き込む。`start` は構造判断を受け取らず、`recorded: false`・`note: null` で記録を開始する。新規項目追加の専用形は、追加後の集合に対する非空の構造判断を 1 値として受け取り、項目追加と一体で記録する（§5.1a）。`recorded_at` のような監査用タイムスタンプは、どのロジック・表示からも参照されない不要フィールドと判断し設計しない | —            |
| `items[].problem`             | 論点（何が問題か・何を決めたいか）。任意の自由記述。`start` では `agenda_wrapper.py` が入力の `combined` 配列の各項目の `text` を `problem` にも置く。`record` で追記・修正でき、状態遷移の判定には関与しない                                                                                                                                                                                                                                                                                                                                                                                      | —            |
| `items[].recommendation`      | 推奨を記す任意の自由記述。`record` で渡す。状態遷移の判定には関与しない                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            | —            |
| `items[].decision`            | 項目の最終判断記録（§3.2）。**`by`・`outcome`・`reason` の 3 値がすべて非空であることが「決着済み」を表す**（下記「状態の表現」参照）                                                                                                                                                                                                                                                                                                                                                                                                                                                              | —            |
| `items[].last_changed_fields` | 直前の更新で変わったフィールド名の配列（表示層 [REQ-021 変更箇所の可視化][DLID-8tpfwph5wzfj] が使う）。**「直前の更新」は記録全体で 1 回分しか存在しない**——書き込みのたびに全項目の値を空にしてから、その書き込みで実際に値を変えた項目にだけ立て直す（下記「直前の更新の一意性」）                                                                                                                                                                                                                                                                                                               | —            |

### 直前の更新の一意性（`last_changed_fields`） DLID-2zcdhf2gg9tx

<!-- satisfies: DLID-xztk84b3dz1y(83a353) DLID-8tpfwph5wzfj(de39c1) -->

`items[].last_changed_fields` が表すのは「**直前の**書き込みで変わった箇所」であり、記録全体で 1 回分しか存在しない。したがって書き込み系の操作はいずれも、全項目の `last_changed_fields` を空にしてから、その書き込みで実際に値を変えた項目にだけ立て直す。

| 書き込み                              | 立つ項目                                           |
| ------------------------------------- | -------------------------------------------------- |
| `start`                               | どれも立たない（全項目が空で始まる）               |
| `record`（既存項目へ値を 1 つ加える） | その項目にだけ、渡された名前 1 つが立つ            |
| `record`（構造判断）                  | どれも立たない（項目の値を 1 つも変えないため）    |
| `record`（新規項目の追加）            | どれも立たない（追加された項目もまだ値を持たない） |

拒否された呼び出し（§5.1 の受理条件を満たさない `record` 等）は記録を保存しないため、直前の印もそのまま残る。

**項目ごとに積み上げてはならない**。一度でも値を書かれた項目が印を持ったまま残ると、進行するほど全項目が「変更あり」として提示され、今回どこが変わったかが読み取れなくなる。これは agenda:[REQ-021 変更箇所の可視化][DLID-8tpfwph5wzfj] が防ごうとしている状態そのものであり、項目数が増えるほど確実に起きる。

### 状態の表現（独立した状態語彙を持たない） DLID-dqgzt9xagwxw

<!-- satisfies: DLID-anc8xcrd30b5(01c72b) DLID-w1fwjdysx0yb(907b81) -->

`status` フィールド・`config.status_vocabulary`/`terminal_statuses`/`active_statuses`は持たない。項目の状態は次の構造的事実だけで表す。

- **`decision`の 3 値（`by`・`outcome`・`reason`）が揃っていない項目**（`decision`キー自体が無い場合・一部だけ埋まっている場合を含む）= 未対応（残件）
- **3 値がすべて非空の項目** = 決着済み。`decision.outcome`が「どう決着したか」（`"adopt"`・`"取り下げ"`・`"対象外"`等、呼び出し側の自由記述）を表す。3 値は 1 つずつ加えられるため、途中の項目は未対応として扱う

`agenda_store.py`は新規項目の初期値として `decision` キー自体を（値 `None` で）持たせる実装を取ってよい——判定は常に上記の値ベースの条件（`decision` が dict で、`by`・`outcome`・`reason` がすべて非空）で行われ、キーの有無そのものを見ないため、初期値としてキーを持たせるか省略するかは実装判断に委ねられる。独立した語彙を持たないことで、`agenda_schema.py`は「`decision`を含む差分パッチかどうか」だけを見て終端相当の検証（§5.1）を課せばよくなり、呼び出し側は語彙を宣言する負担（旧`--status-vocabulary`等）を持たない。

**値の境界は JSON の構文自身が持つ**。`background` / `essence` 等の自由記述フィールドに区切り文字・改行・記号が含まれても、JSON の文字列リテラルとしてエスケープされるため保存が破損しない。

### 4.1 機密情報の扱い DLID-g086ebx0z4sr

<!-- satisfies: DLID-stghnyntygh4(e75c6c) -->

`agenda_store.py` / `agenda_render.py` は、渡された値に機密情報が含まれるかどうかを判定しない（[REQ-019 呼び出し側からの受け取り方][DLID-w1fwjdysx0yb]「内容の妥当性の判定は呼び出し側が行う」と同じ分担）。機密情報の検知・除外・マスキングは呼び出し側の責務であり、`agenda` 機構は呼び出し側が既にマスキング済みの値を受け取る前提で保存・表示する。

- 呼び出し側は、機密情報を検知した項目について、値そのものではなく「どこに」「どの種類の」機密が含まれるかを `background` 等のフィールドへ記述する
- `agenda_store.py` / `agenda_render.py` はこの制約を検証しない。**検証を課さない理由**は、機構が受け取った文字列が機密情報を含むか否かを判定する手段を原理的に持たないためである（[REQ-019 個別処理の前に構造の妥当性を判定する][DLID-5x3m6k1g1tct] と同じ判定主体の分離: 機構は形式のみを扱い、内容の妥当性は呼び出し側が担う）

## 5. 状態遷移設計 DLID-x5ctrr7x5rx0

### 5.1 遷移の必要条件 DLID-58fjknx8x76s

<!-- satisfies: DLID-5x3m6k1g1tct(5d0873) DLID-xa1ts5q4hkhq(c58e5f) DLID-stbrje0y3bn2(b5f619) -->

`agenda_schema.py` の `required_fields_for()`/`validate()` が、必須フィールドを宣言的に定義する（散文の禁止事項に依存しない）。`record` 呼び出しが渡した項目パッチのキー集合（`patch_keys`）を見て条件を決める——状態語彙は存在しないため、遷移先の値そのものを解釈しない。名前はドット区切りの入れ子表記（`decision.by` 等）で渡る。**必須フィールドの非空チェックは、今回のパッチだけではなく、既存項目へパッチを適用した後の項目全体に対して行う**——`background`/`essence`が前回以前の`record`呼び出しで既に保存済みの値であっても、今回`decision.*`を渡すタイミングで満たされていれば足りる。

| 判定条件                                                                | 必須フィールド                                    |
| ----------------------------------------------------------------------- | ------------------------------------------------- |
| 項目へ値を加える呼び出し（`patch_keys` が空でない。値の種類を問わない） | `structural_judgment.recorded == true` であること |
| そのうち `decision.*` を含む呼び出し                                    | 上に加えて `background`・`essence` が空でないこと |

`decision` の 3 値（`by`・`outcome`・`reason`）は 1 つずつ加えるため、`decision.*` を加える呼び出しで残りの値の未記入を不足として返さない。項目へ値を加えない呼び出し（構造判断だけを記す `record`）には、いずれの条件も課さない。

条件を満たさない `record` 呼び出しは拒否し、不足しているフィールド名を含む `{"ok": bool, "missing_fields": list[str]}` を返す。呼び出し側はこれを利用者へ提示できる。

**決着は `decision` の 3 値がすべて空でないことをもって判定する**（`is_settled()`）。2 値までしか揃っていない項目は未決着である。**残件数はこの述語で未決着と判定される項目の件数として算出する**。`pending_item_ids()` はその `id` を返し、`handle_pending()` が件数を導出する。§7 の記録削除条件と [DES-077 状態欄の導出][DLID-s0h8dynx7kf8] の表示も同じ決着条件に揃える。

### 5.1a 新規項目の追加に伴う構造判定の再要求 DLID-jh4wwxwmr12b

<!-- satisfies: DLID-5x3m6k1g1tct(5d0873) -->

`record` は 3 つの形を持ち、新規追加は専用の形（`record --new`）として区別する（§6）。項目の追加は、`structural_judgment.recorded` を「一度立てば立ちっぱなしの単一フラグ」として扱うと整合しない——`start` 時点で下した「集合全体に構造的な誤りがないか」という判断は、その後 `record` で項目が追加され集合そのものが変わった時点で古くなる。

この不整合を解消するため、次の前提条件を課す。**中間状態を永続化しない**（新規追加と再判定を同一の `record` 呼び出し内でアトミックに完結させ、判定が古いまま保存される瞬間を作らない）。

| `record` 呼び出しの種類              | 課す前提条件                                                                                                                                                     |
| ------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 新規追加（専用の形）                 | 構造判断の記述（非空文字列）を伴うこと。伴わなければ呼び出し全体を拒否し、項目・判定ともに保存しない                                                             |
| 既存項目の更新（`--item-id` で指す） | 構造判断の記述は不要（既存の判定が現在の集合を表し続けているため）。存在しない `id` を指した場合は拒否する（新規項目が生まれるのは新規追加の呼び出しだけである） |

この判定は §5.1 表の「個別項目への遷移全般」の行と独立に働く——後者は「`decision` を書く瞬間に `recorded == true` であること」を課すのに対し、本節は「新規項目を追加する瞬間に、その追加後の集合について再判定済みであること」を課す。両者を組み合わせることで、`start` 後に追加された項目を含めて構造判定が漏れなく及ぶ。構造判断は項目パッチとは別枠でレコード直下へ記録する（§6.1）。

### 5.2 構造判定の単位 DLID-a46n73dhbfp7

<!-- satisfies: DLID-5x3m6k1g1tct(5d0873) -->

構造判定の単位は `start` に渡された項目と、その記録に追加された項目の集合である。判定は記録全体に 1 つ置き、項目を追加するときは追加後の集合に対する判断を同時に記す（§5.1a）。現行の `review`・`consult` の会話の区切りから集合を組み立てる処理は、この CLI の責務ではない。

## 6. 入力インターフェース設計 DLID-qfhrzrrmv0w9

AI から agenda への入力は、**AI が渡し方そのもの（値の並べ方・書式）を組み立てない**ことを原則とする。**AI はファイルを書かず、JSON を組み立てない。** 入力境界は `agenda_wrapper.py` の CLI である。`start` は `combined` 配列を持つ JSON を、判断の記録は 1 回に 1 値を、標準入力から受け取る。入れ物（`config` / `items` / パッチ）を組み立てるのは `agenda_wrapper.py` であり、JSON への書き込みは常に `agenda_store.py` 自身が行う。

`agenda_store.py` の `start` と 3 形の `record` は**関数呼び出し専用**であり CLI を持たない（AI の文章を引数に載せる経路を残さないため）。`agenda_wrapper.py` は AI に `start` / `record` / `pending` / `next` / `finish` の CLI を公開し、受け取った入力をメモリ上で store の関数へ渡す。`agenda_store.py` 自身が CLI を持つのは `pending` / `next` / `finish` の 3 つで、いずれも AI の文章を受け取らない。

```bash
# アジェンダを開始する（wrapper が上流の出力を標準入力から読み、入れ物を組み立てて渡す）
python3 agenda_wrapper.py --origin review start < <combined 配列を持つ JSON>
#   start(path, config={"item_fields": [], "severity_field": "severity"}, items=[...])
#   - config.identity は agenda_store.py 自身が path の親ディレクトリ名から導出する
#   - 構造判断は start では受け取らず、続く record の 1 回で受ける
#   - item_fields は空である（重大度は項目の直下に置かれ、fields へ入れる属性が無い）

# 判断を記録する（3 形。本文はいずれも標準入力から読む）
python3 agenda_wrapper.py --origin review record --structural < <構造判断の記述>
#   record_structural_judgment(path, note) … 構造判断を記す（非空必須）
python3 agenda_wrapper.py --origin review record --item-id <id> --field <name> < <本文>
#   record_item_value(path, item_id, name, value) … 既存項目へ値を 1 つ加える
python3 agenda_wrapper.py --origin review record --new < <構造判断の記述>
#   record_new_item(path, note) … 新規項目を足し、採番した id を返す（非空の構造判断を伴う）

# 次に扱う項目・残件を数えずに得る
python3 agenda_wrapper.py --origin review next
python3 agenda_wrapper.py --origin review pending

# 終える（全項目が決着していれば削除、残っていれば残件数を返す）
python3 agenda_wrapper.py --origin review finish
```

`next` は次の項目を、`pending` は残件を返す。呼び出し側は、これらの操作で次の項目と残件を知るため、人間向けの HTML を読み戻さない。

**失敗は既定値で補わない**: 各コマンドは JSON の読み書きに失敗した場合、非ゼロ終了と `{"status": "error", "message": "..."}` を返す。呼び出し側は成功を仮定して進行しない。

### 6.1 `record`のセマンティクス（1 回 1 値） DLID-vfmbeh1t5xvj

<!-- satisfies: DLID-0ezzkxkzbdrz(651cb2) DLID-mpxqmkdqyk0g(e854b2) DLID-w1fwjdysx0yb(907b81) -->

`record` は**1 回の呼び出しで 1 つの値だけ**を受け取る。値の名前を引数で指定し、本文を標準入力から読む。渡された名前だけを既存項目へマージし、渡されなかったキーは変更しない。

- **値の名前は呼び出し側が自由に決める**。agenda は保存するだけで意味を解釈しない。agenda が読むのは §4 のキーに限る
- **ドット区切りの名前は入れ子として扱う**（`decision.by` を 1 つずつ積んでも先に加えた値が消えない）
- **agenda が自ら書くキー（`id` / `last_changed_fields`）は名前として受け付けない**。入れ子表記（`id.x` 等）でも拒否する。受け付けると識別子が書き換わり §3 の採番と両立しない。`fields` / `decision` そのものも受け付けないが、その配下（`fields.severity` / `decision.by`）は受け付ける
- **構造判断は項目パッチではなくレコード直下（`AgendaRecord.structural_judgment`。§3.2）へ書く**。専用の呼び出しを持ち、項目への値の記録とは経路が分かれる
- **入力の形式を検査しない**（許可キー集合・型検証を持たない）。入れ物を組み立てるのが script である以上、形が壊れるのはバグであり、実行時の検査で受け止める対象ではない。状態遷移の必要条件（§5.1）は形式検査ではないので残る
- `last_changed_fields`（§4）は、渡された名前をそのまま（例: `decision.by`）記録する
- **理由（[REQ-019 の AI 生成量の要件][DLID-mpxqmkdqyk0g] との対応）**: 全フィールドを毎回書き直すフルオブジェクト方式は、一部だけを変える更新でもAIに無関係なフィールドの再送を強いる。これは「記録の維持にAIが使う出力量を減らす」という本機構の目的に反する
- **理由（AIが渡し方を組み立てない）**: 複数の値を 1 回で渡すには値を区切る書式が要り、その書式を AI が組み立てることになる。1 回 1 値にすれば区切りそのものが不要になる

### 6.2 正常系のコマンド・関数呼び出し順序 DLID-b5kphwpnwtty

<!-- satisfies: DLID-stbrje0y3bn2(b5f619) DLID-kz9f21jfcs5e(d52cf8) -->

本節は呼び出し側と `agenda_wrapper.py` の CLI、および wrapper と `agenda_store.py` の関数呼び出しを扱う。図の順は呼び出し例であり、`background` と `essence` の順序や `decision` 内の 3 値の順序は契約ではない。受理条件は §5.1 が定める。

```mermaid
sequenceDiagram
    actor Consult as CLI の呼び出し側
    participant Wrapper as agenda_wrapper.py
    participant Store as agenda_store.py

    Consult ->> Wrapper: CLI start（上流scriptの出力を標準入力）
    Wrapper ->> Store: start(path, config, items[])
    Store -->> Wrapper: {status, path, content_version}
    Wrapper -->> Consult: 同左（構造判断は未記録）

    Consult ->> Wrapper: CLI record --structural（noteを標準入力）
    Wrapper ->> Store: record_structural_judgment(path, note)
    Store -->> Wrapper: {status: ok, content_version: N}
    Wrapper -->> Consult: 同左

    loop 残りがある間
        Consult ->> Wrapper: CLI next / pending
        Wrapper ->> Store: next / pending
        Store -->> Wrapper: 次の項目 / 未記入欄 / 残件
        Wrapper -->> Consult: 同左

        loop 加える値の数だけ（1 回に 1 値）
            Consult ->> Wrapper: CLI record --item-id --field（valueを標準入力）
            Wrapper ->> Store: record_item_value(path, item_id, name, value)
            alt 構造判断が未記録、または decision.* を加える時点で background/essence が空
                Store -->> Wrapper: {status: error, ok: false, missing_fields: [...]}
                Wrapper -->> Consult: 同左
            else 受理条件を満たす
                Store -->> Wrapper: {status: ok, content_version: N}
                Wrapper -->> Consult: 同左
            end
        end
    end

    Consult ->> Wrapper: CLI finish
    Wrapper ->> Store: finish
    Store -->> Wrapper: {status: ok, deleted: true} または {deleted: false, remaining_count: N}
    Wrapper -->> Consult: 同左
```

## 7. 置き場・個数・寿命設計 DLID-9j1zv12z3263

`agenda_wrapper.py` が受け付ける起点値は `--origin review` のみで、これは CLI の値であり、現行の `review` が呼び出すという意味ではない（§1）。記録は Git ルートの `.temp/forge/review/agenda.json` で、プロジェクトごとに 1 つの固定パスである。

`finish` を明示的に呼ぶと、全項目が決着している場合に限り `agenda.json`・`agenda.html`・`agenda_state.js` を削除する。未決着の項目があれば記録を残し、残件数と ID を返す。これは agenda 自体の寿命の契約であり、`review` の終端処理や次回起動時の確認とは連動しない。

### 個数を 1 つに置く理由 DLID-7enywg1cby7d

<!-- satisfies: DLID-9qsb2ca8mxkc(bae954) -->

この CLI は記録の識別子を受け取らず、プロジェクト内の固定パスを操作する。1 つの記録を扱う範囲では、識別のための名前や列挙のための境界を持つ必要がない。`config.identity` はその記録の表示名の材料であり、HTML の見出しは `review`、タブのタイトルは `アジェンダ: review` となる（[DES-077 テンプレート][DLID-gmcgrtf5m2js]）。

## 8. 表示生成設計 DLID-jqxg5zgkyk5y

表示層（`agenda_render.py`、HTML 生成・状態表示・更新方式）の設計は [DES-077][des-077] が持つ。本文書はデータ保存層の責務として、書き込み成功後に表示層の再生成を呼び出す契約（§8.1）のみを扱う。

### 8.1 再描画のトリガー（呼び出し側から独立させる） DLID-f8rj3w7wjrzr

<!-- satisfies: DLID-kr6q98nabe64(597bd8) DLID-y6qky6vadxwn(fcba99) -->

**`agenda_store.py` の書き込み系関数（`start`・3 形の `record`）は、JSON への書き込みが成功した直後に `agenda_render.py` を呼び出し、表示を再生成する。** 呼び出し側が明示的に再描画を要求する CLI コマンド・引数は持たない。

- **理由**: 再描画の要否・タイミングを呼び出し側の記憶に委ねると、`record` の後に再描画を呼び忘れた場合、提示が記録（`agenda.json`）より古いまま取り残される。これは [REQ-021 提示と記録の一致][DLID-kr6q98nabe64]「提示の内容と記録の内容が食い違わないこと」が禁じる状態そのものであり、呼び忘れという人的な失敗経路を許すことになる。生成のトリガーを機構側（`agenda_store.py`）に持たせることで、記録が変わった時点で提示も必ず追従する構造にする
- `start`・`record` はいずれも `content_version` を増やし、`agenda.html` と `agenda_state.js` を再生成する。開いているタブが更新を検知する仕組みは [DES-077 世代番号の比較][DLID-s8t7ab2se581] が定める
- **実装方針**: `agenda_store.py` は書き込み成功後、`agenda_render.py` の描画関数を呼び出す（同一プロセス内の関数呼び出し、または軽量なサブプロセス起動）。読み取り専用コマンド（`next`・`pending`）は記録を変更しないため再描画を伴わない
- **失敗時の扱い**: 再描画に失敗した場合も、成功した JSON の更新は巻き戻さない。記録を正本とし、再描画の失敗は `status: partial` として呼び出し側に伝える

## 9. テスト設計 DLID-nv5b7c2xgds6

<!-- satisfies: DLID-0ez59rcybk15(b972be) -->

- **単体テスト対象**:
  - `agenda_store.py`: `structural_judgment` 未記録時は種類を問わず項目への値追加が拒否されること（[REQ-019 個別処理の前に構造の妥当性を判定する][DLID-5x3m6k1g1tct]）、`decision.*` の各値は `background` / `essence` が非空なら 1 つずつ受理され、残りの `decision` 値を同じ呼び出しの必須条件にしないこと（§5.1）、JSON 読み書き失敗時に既定値で補わず明示エラーを返すこと（[REQ-019 失敗の可視性][DLID-y6qky6vadxwn]）、`next_item_id()` / `pending_item_ids()` が `decision.by`・`decision.outcome`・`decision.reason` の 3 値すべてが非空かという決着述語に基づき次項目・残件（`pending_item_ids()` の呼び出し元が `len()` で導出する）を正しく返すこと（[REQ-019 次の行動を数えずに得られる][DLID-stbrje0y3bn2]）、`start` / 3 形の `record` の書き込み成功後に `agenda_render.py` が自動的に呼ばれること・呼び出しが失敗しても記録側の状態遷移は成立したままであること（§8.1）、各書き込みで `content_version` が 1 増えること、`items[].last_changed_fields` がその呼び出しで加えた 1 つの名前と一致し、**同時に他の項目の `last_changed_fields` が空になること**（[REQ-019 変更情報の保持][DLID-xztk84b3dz1y]・上記「直前の更新の一意性」。別項目を続けて更新しても印が累積しないこと、構造判断・新規追加ではどの項目にも印が立たないこと、拒否された呼び出しでは印が変わらないこと）、`finish` が 3 値の揃わない項目を残したまま呼ばれても記録を削除せず、全項目で 3 値が揃った場合に削除すること
  - `agenda_schema.py`: 受理条件の判定（§5.1 の表と決着の述語。入力の形式検査は持たない）
  - `agenda_render.py` の単体テストは [DES-077 テスト設計][DLID-ps0be4pzpnf0] が持つ
- **統合テスト対象**: `start`（項目群を渡す） → 構造判断を記す `record` → 項目へ値を 1 つずつ加える `record` × N（背景・本質・決着の 3 値） → `next`/`pending` → `finish`の一連の呼び出しで、記録が意図通り遷移すること。あわせて、各書き込み操作の直後に表示が再生成され、内容が最新の`agenda.json`と一致すること（§8.1・[DES-077][des-077]）

## 10. AI 生成量の要件の充足の測定方法 DLID-as3acm82nvgv

[REQ-019 の AI 生成量の要件][DLID-mpxqmkdqyk0g] の充足を、次の手順で測定する。この測定には、AI が読み取った量を含めない。

- **比較対象**: 討議ファイルの書式を AI が手動で組み立てて維持する従来方式。会話にだけ提示状態を持つ現行の `review` は、この比較対象ではない
- **測定単位**: 1 項目を決着させるまでに AI が生成した文字数（コンソール出力 + ファイルへの書き込み内容の合計。ツール呼び出しの引数文字列を含む）
- **計測方法**: 同一シナリオを両方式で実行し、上記測定単位をシナリオ全体で合計して比較する。現行の `consult` は従来方式を実行しないため、その測定値は未確認である

## 11. 使用する既存コンポーネント DLID-jc0mdvna3ek6

| コンポーネント         | ファイルパス                                  | 用途                                      |
| ---------------------- | --------------------------------------------- | ----------------------------------------- |
| 単一責務モジュール構成 | `plugins/forge/scripts/plan/plan_contract.py` | `agenda_schema.py` のモジュール構成の参考 |

[des-077]: DES-077_agenda_display_design.md "0e895f72d12a DLID-8s8p9ah1hyry"
[DLID-mpxqmkdqyk0g]: ../requirements/REQ-019_agenda_record.md#ai-が生成するのは判断の内容だけ-dlid-mpxqmkdqyk0g "e854b2f3d412 DLID-mpxqmkdqyk0g"
[DLID-h3hyw6q2h0k3]: DES-077_agenda_display_design.md#31a-重大度は絵文字ではなくパステル配色--テキストラベルで表す-dlid-h3hyw6q2h0k3 "961768e60289 DLID-h3hyw6q2h0k3"
[DLID-gmcgrtf5m2js]: DES-077_agenda_display_design.md#3-テンプレートの構造-dlid-gmcgrtf5m2js "bf81ec519587 DLID-gmcgrtf5m2js"
[DLID-s0h8dynx7kf8]: DES-077_agenda_display_design.md#33-状態欄の導出独立フィールドを持たない-dlid-s0h8dynx7kf8 "159cc4d0f2a9 DLID-s0h8dynx7kf8"
[DLID-s8t7ab2se581]: DES-077_agenda_display_design.md#42-採用方式-世代番号の比較による全体再読み込み-dlid-s8t7ab2se581 "6617c7f6e9a9 DLID-s8t7ab2se581"
[DLID-ps0be4pzpnf0]: DES-077_agenda_display_design.md#5-テスト設計-dlid-ps0be4pzpnf0 "66b8ccd16966 DLID-ps0be4pzpnf0"
[DLID-3px7cfx6a0ne]: ../../design/DES-078_consult_dialogue_flow_design.md#8-未確定事項-dlid-3px7cfx6a0ne "1e0b18c50d49 DLID-3px7cfx6a0ne"
[DLID-xztk84b3dz1y]: ../requirements/REQ-019_agenda_record.md#変更情報の保持-dlid-xztk84b3dz1y "83a353f227ff DLID-xztk84b3dz1y"
[DLID-5x3m6k1g1tct]: ../requirements/REQ-019_agenda_record.md#個別処理の前に構造の妥当性を判定する-mandatory-dlid-5x3m6k1g1tct "5d0873bf84f7 DLID-5x3m6k1g1tct"
[DLID-w1fwjdysx0yb]: ../requirements/REQ-019_agenda_record.md#呼び出し側からの受け取り方-dlid-w1fwjdysx0yb "907b8129c27a DLID-w1fwjdysx0yb"
[DLID-8tpfwph5wzfj]: ../requirements/REQ-021_agenda_display.md#変更箇所の可視化-dlid-8tpfwph5wzfj "de39c1002054 DLID-8tpfwph5wzfj"
[DLID-kr6q98nabe64]: ../requirements/REQ-021_agenda_display.md#提示と記録の一致-dlid-kr6q98nabe64 "597bd81b281f DLID-kr6q98nabe64"
[DLID-stbrje0y3bn2]: ../requirements/REQ-019_agenda_record.md#次の行動を数えずに得られる-dlid-stbrje0y3bn2 "b5f6193cb974 DLID-stbrje0y3bn2"
[DLID-y6qky6vadxwn]: ../requirements/REQ-019_agenda_record.md#失敗の可視性-dlid-y6qky6vadxwn "fcba995ba6fd DLID-y6qky6vadxwn"
[req-019]: ../requirements/REQ-019_agenda_record.md "cbe7d8ae3ed5 DLID-0868m80sm7hy"
[dl-bxh8bp]: ../../../resident-reviewer/design/DES-101_resident_reviewer_design.md#313-採否を聞くときに渡すもの "55841dcf333f dl-bxh8bp"
