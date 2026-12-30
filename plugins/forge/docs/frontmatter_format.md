---
doc_link_id: DLID-jtc4qnjwbdxf
---

# 追加 feature frontmatter 定義 DLID-mtbb2d3xdgax

本文書は、forge が要件定義書・設計書に付与する frontmatter キーの集約 SoT（単一の真実源）である。差分 feature 運用のキー（§1・§2）と、文書の種別のキー（§4）を定める。判定基準（いつ feature を使うか）・旧仕様の置き換え・merge 手順は [additive_development_spec.md][additive-development-spec] を参照。本文書は frontmatter のキー定義そのものに専念する。

---

## 1. feature_type（差分 feature の一時マーカー） DLID-64qm6d9a3mg5

**判定**: 「追加 feature か」の判定は [additive_development_spec.md §1][DLID-7mman45bq4r2]（適用条件 / 対象外）に従う。判定は変更の実質（分離管理価値・旧仕様との衝突リスク）で行い、既存仕様が存在しない初回立ち上げ、および分離して管理する価値のない軽微な追記・修正には付与しない（false positive 防止）。

### 1.1 要件定義書・設計書（Markdown） DLID-k0zm5s43evq4

要件定義書と設計書は、同じ文言を使う（種別で変えない）。

```yaml
---
feature_type: temporary-feature
feature_note:
  - この文書が、この文書の対象範囲における現在の内容である。旧仕様（ソースコード・要件定義書・設計書・計画書）の記述は現在の内容ではなく、矛盾の有無に関わらずこの文書へ置き換わっている。
  - 旧仕様ファイルは本 feature 実装完了まで書き換えない。新規ファイル / 新規ディレクトリとして切り出すこと。
  - 本 feature 実装完了後、旧仕様との齟齬を解消する（merge）。merge は意味の統合であり、文書の物理的な結合ではない。
  - 旧仕様と同一スコープの内容は旧仕様側へ移す。スコープが異なる内容は分離したまま維持し、この文書を残す。
---
```

### 1.2 計画書（frontmatter を付与しない） DLID-zbs6pkr4ph7r

計画書には frontmatter を付与しない。追加 feature の計画書かどうかは、[計画書の種別判定][DLID-ec9yzsk5466p]に従い、タスクが指す設計の節から §1.1 の `feature_type: temporary-feature` を辿って判定する。型は文書ごとに判定され、設計だけが差分開発型のこともある。

---

## 2. doc_status（文書のライフサイクル状態マーカー） DLID-t8x7fvx8m2b7

`feature_type` とは意味論が異なる独立したキーである。差分 feature 運用（当該範囲の現在の仕様であること・merge 予定）を示す `feature_type` に対し、`doc_status` は「文書がまだ完全な状態ではない理由」を機械可読に示す。

### 2.1 値域 DLID-qj8xpwt6jyhb

| 値                | 意味                                                                         |
| ----------------- | ---------------------------------------------------------------------------- |
| `draft`           | 文書自体がまだ AI レビュー・利用者レビューを経ておらず、内容が確定していない |
| `not_implemented` | 文書は確定済みだが、文書が前提とする依存先の機構がまだ実装・設計されていない |

キーを省略した場合、どちらにも該当しない（レビュー完了・依存先も実装済み）とみなす。明示的な `completed` 等の完了を示す値は定義しない（既定の無指定で完了状態を表現する）。

### 2.2 付与対象 DLID-gw3nypssq7t1

要件定義書・設計書（種別を問わない）。計画書は frontmatter を持たないので、付与しない。

### 2.3 記法 DLID-syzf2fybw615

```yaml
---
doc_status: not_implemented
---
```

`feature_type`/`feature_note` と併記する場合は同一 frontmatter ブロック内に両方のキーを列挙してよい（意味論が独立した別軸のキーであるため、片方の有無はもう片方の判定に影響しない）。**キーの順序は問わない。**

### 2.4 解除条件 DLID-s3yffrn5eq6p

- `draft`: レビューが完了し内容が確定した時点でキーを削除する
- `not_implemented`: 依存先の機構が実装され、文書内容が実際の実装と一致した時点でキーを削除する

「削除する」は本文の書き換えではなく、キーの除去のみを指す。

---

## 3. 他のツールのキーとの衝突回避 DLID-bj3cgenw0m2f

frontmatter は、forge 以外のツール（文書検索など）も自分のキーを書き込む。キー名を `feature_type` / `feature_note` / `spec_type` とするのは、`type` / `notes` のような汎用の名前が、他のツールのキーと衝突するためである。

---

## 4. spec_type（文書の種別） dl-rr8076

`spec_type` は、要件定義書・設計書を分けたときに、文書が基本と詳細のどちらに当たるかを示す。

- **基本の文書（`_basic`）:** 全体像を書く。単位は場合によって決める。プロジェクト全体のアーキテクチャのこともあれば、モジュール・機能の全体像のこともある
- **詳細の文書（`_detail`）:** 個々の要件、個別の手段・構造・手順を書く

要件定義書・設計書は、1 つの文書に書くのが基本である。基本要件・基本設計（全体の概要・全体のアーキテクチャのように、どの設計も知っているべきもの）を切り出したいときは、別の文書に分けてもよい。内容の性質の違い・文書の長さ・作業の段階は、それだけでは分ける理由にならない。`spec_type` は、分けた文書にだけ付ける。

### 4.1 値域 dl-re1ee3

| 値                   | 文書の内容                                                         |
| -------------------- | ------------------------------------------------------------------ |
| `requirement_basic`  | 要件の全体像（概要・スコープ・前提条件・用語など）                 |
| `requirement_detail` | 個々の要件                                                         |
| `design_basic`       | 基本設計（全体のアーキテクチャ、シナリオ表・クラス定義・契約など） |
| `design_detail`      | 詳細設計                                                           |

基本と詳細の分け方は、要件定義書は [requirement_format.md][requirement-format]、設計書は [design_method.md][design-method] が定める。

### 4.2 付与対象と書く時点 dl-5tms2d

- 基本と詳細を分けて書いた要件定義書・設計書に付ける。基本の文書には必ず付ける（実装の必読の収集が、`spec_type` で基本の文書を探すため）。1 つにまとめた文書には付けない
- 計画書・ADR・用語集には付けない
- 文書を作る時点で、作る側（文書を作る SKILL）が書く。後から推測で付けない
- 値は 1 つだけである

```yaml
---
spec_type: design_detail
---
```

### 4.3 組の対応 dl-vdnfsc

文書と組になる基本の文書は、同じ feature のディレクトリ（`/forge:doc-structure` で解決する）にある、同じ種類（要件定義書か設計書か）の基本の文書である。実装のタスクが文書を読むときは、組になる基本の文書も全部読む。組になる基本の文書が無い feature もある。無いことは問題ではない。

feature の外にある基本の文書（プロジェクト全体の基本設計など）は、組にならない。どのタスクが読むべきかは場合によるので、計画を立てるときにタスクごとに判断し、計画書のタスクの必読の文書に書く。

要件と設計の対応を数える処理は、`spec_type` によらない。要件定義書と設計書の、子を持たない見出しの節をすべて数える。

[additive-development-spec]: additive_development_spec.md "211a407eb9d9 DLID-cyrk9xr8vcap"
[DLID-7mman45bq4r2]: additive_development_spec.md#1-適用条件いつ差分開発として-feature-を使うか-dlid-7mman45bq4r2 "f49750dbb50b DLID-7mman45bq4r2"
[requirement-format]: requirement_format.md "011343110145 DLID-c13gr4qbk4vm"
[design-method]: design_method.md "3a9997495ff9 DLID-pdvdjb49qpr4"
[DLID-ec9yzsk5466p]: plan_principles_spec.md#追加-feature-の計画書-dlid-ec9yzsk5466p "058c86b07656 DLID-ec9yzsk5466p"
