---
doc_link_id: DLID-c13gr4qbk4vm
---

# 要件定義書 デフォルトフォーマット DLID-xce107ay8m4n

プロジェクト固有の「要件定義書 フォーマット」が見つからない場合に使用する汎用フォーマット。

作成原則: [spec_priorities_spec.md][spec-priorities-spec]
要件との境界: [spec_design_boundary_spec.md][spec-design-boundary-spec]

---

## 追加 feature 用 frontmatter DLID-zxhcbgbna01e

**[additive_development_spec.md §1][additive-development-spec-1] の判定で追加 feature に該当する要件定義書を作成するときに限り**、文書先頭に以下の YAML frontmatter を含めること。判定は変更の実質（分離管理価値・旧仕様との衝突リスク）で行い、文書操作の形式（新規作成か追記か）では判定しない。分離して管理する価値のない軽微な追記・修正、および既存仕様が存在しない初回立ち上げ時は含めない。

この要件定義書は、その対象範囲において旧仕様を置き換えている。旧仕様の記述はまだ更新されていないだけである。文書全体がこの性質を持つため、本文ブロックではなく frontmatter にメタ情報として宣言する。

`feature_type: temporary-feature` を付与し、feature_note に①この文書が対象範囲における現在の仕様であり旧仕様の記述は置き換わっていること②旧仕様ファイルは書き換えず新規ファイル・新規ディレクトリへ切り出すこと③実装完了後に旧仕様との齟齬を解消する（merge）こと④同一スコープの内容は旧仕様側へ移しスコープが異なる内容は分離維持すること、の4点を記載する。frontmatter の正式な文言は [frontmatter_format.md §1.1][frontmatter-format-1-1] を参照。

全文書種別（要件・設計・計画）の frontmatter 集約 SoT: [frontmatter_format.md][frontmatter-format]
判定基準・旧仕様の置き換え・merge 手順: [additive_development_spec.md §1][additive-development-spec-1]

---

## 要件ID カタログ DLID-j4h05z7z0r5x

プロジェクトの性質に合わせて必要なものを選んで使用する。使わない ID は定義しない。

| ID prefix   | 対象               | 主な用途                                                      |
| ----------- | ------------------ | ------------------------------------------------------------- |
| `APP-xxx`   | アプリ概要         | アプリの目的・価値・主要機能の概要定義                        |
| `SCR-xxx`   | 画面               | 画面ごとの表示要件・操作要件（UI を持つプロジェクト）         |
| `CMP-xxx`   | UI コンポーネント  | 再利用可能な UI コンポーネントの要件                          |
| `THEME-xxx` | デザイントークン   | カラー・タイポグラフィ・スペーシング等のデザイン定義          |
| `NAV-xxx`   | ナビゲーション     | 画面遷移・ルーティング構造                                    |
| `FNC-xxx`   | 機能要件           | ユーザーが実行できる操作・システムの振る舞い                  |
| `BL-xxx`    | ビジネスロジック   | 計算ルール・バリデーション・業務ルール                        |
| `DM-xxx`    | データモデル       | エンティティ定義・保存データの構造                            |
| `API-xxx`   | API エンドポイント | REST/GraphQL 等のエンドポイント仕様（バックエンド・外部連携） |
| `EXT-xxx`   | 外部連携           | 外部サービス・SDK・ライブラリとの連携要件                     |
| `NFR-xxx`   | 非機能要件         | 性能・可用性・スケーラビリティ等                              |
| `SEC-xxx`   | セキュリティ       | 認証・認可・データ保護要件                                    |
| `ERR-xxx`   | エラー定義         | エラーコード・エラーハンドリング方針                          |
| `INT-xxx`   | インテグレーション | サービス間連携・イベント・メッセージング                      |
| `BUG-xxx`   | バグ報告           | 不具合修正・既知バグのトラッキング                            |
| `GLS-xxx`   | 用語集             | 特有の意味を持つ語の定義（要件側。書式は文書スタイル指針 §9） |

カタログの prefix は、文書の ID（ファイル名と H1 の `{要件ID}`）に使う。要件 1 件の見出しには付けない（下記「要件の単位と ID」）。

---

## 要件の単位と ID dl-te8hw0

設計書・計画書は、要件を見出しの節で指す（[文書スタイル指針 §5.3][document-style-guide-5-3]）。どの単位で参照されるかを考えて、見出しを切る。

- 見出しの節が、文書検索の識別子で指せる最小の単位である。設計書・計画書から 1 件として参照される要件は、1 つの見出しにする。見出しは要件の名前にし、項目の ID の前置きを付けない。節番号は付けてよい（例: `### 3.1 計画書を作る {見出しの識別子}`。[文書スタイル指針「見出しの書き方」][dl-xbxsg4]）
- 1 つの節に複数の要件を並べてよい（箇条書き・表のどちらでもよい）。項目を個別に参照される見込みがあるときは、各項目に、その節の中で一意な項目の ID を付ける（例: `R-1`）。表にすると、項目と ID の対応が読みやすい。項目は、節へのリンクと項目の ID の組で参照される
- 項目の ID は、その節の中で一意にする。文書をまたいで一意である必要は無い

---

## 本体フォーマット DLID-6qbgqbk1xcw9

```markdown
<!-- 追加 feature の場合、ここに上記 frontmatter を挿入する -->
<!-- すべての見出しの行末に、書く時点で文書検索の識別子を付ける（文書スタイル指針「見出しの書き方」）。下の見出しでは省略している -->

# {要件ID} {機能名} 要件定義書

用語集: [{用語集の ID}][{ラベル}]{用語集がある場合のみ。複数あるときは `、` で区切る。リンクの定義は文書末尾に置く}

## 概要

{この要件の目的・対象ユーザー・その機能がユーザーにもたらす価値を1〜3文で記述}

## 前提条件

- {この機能が利用可能になる条件}

## 要件一覧

### {要件の名前}

{要件 1 件。参照される単位ごとに見出しを切る。節の中の項目を個別に参照される見込みがあれば、項目の ID を付ける}

- 表示: {画面に表示される要素}
- 操作: {ユーザーが実行できるアクション}
- 入力: {入力値の制約}
- 出力/遷移先: {結果や画面遷移}

### エラーケース

| 条件 | 分類（回復可能 / 回復不能） | 回復の手段 / 利用者への報告 |
| ---- | --------------------------- | --------------------------- |

## 未確定事項

| ID      | 内容 | 期限 |
| ------- | ---- | ---- |
| TBD-001 |      |      |
```

### エラーケースの書き方 DLID-pzsvndgxcyfb

エラーケース節の分類は [error_classification_spec.md §3][error-classification-spec-3] に従う。回復可能なエラーには回復の手段を、回復不能なエラーには利用者へ報告する内容を書く。判定できる事象（同 §2.1）はエラーではないので、この節に書かない。

---

## 重大度カタログ DLID-6ygh93jm4py6

本フォーマットの各規範を、違反時の重大度に対応付ける。レビュー時の severity 判定はこの表を SoT とする。criteria 側で重大度を判定してはならない。

### 追加 feature 用 frontmatter DLID-29nvbbd9e3rm

判定（追加 feature か否か）は [additive_development_spec.md §1][additive-development-spec-1]（適用条件 / 対象外）に従う。判定は変更の実質（分離管理価値・旧仕様との衝突リスク）で行い、既存仕様が存在しない初回立ち上げ、および分離して管理する価値のない軽微な追記・修正は対象外（false positive 防止）。

| 違反パターン                                                                 | 違反時の重大度 | 理由                                                                                    |
| ---------------------------------------------------------------------------- | -------------- | --------------------------------------------------------------------------------------- |
| 追加 feature 要件定義書に `feature_type: temporary-feature` frontmatter 欠如 | 🟡 major       | 当該範囲の現在の仕様であることと merge 予定が宣言されず、生成経路を問わず取りこぼされる |

[spec-priorities-spec]: spec_priorities_spec.md "b68b930cec1d DLID-f9ny9e932trv"
[spec-design-boundary-spec]: spec_design_boundary_spec.md "e0d1a83f7e47 DLID-h9h90g9wcy8f"
[additive-development-spec-1]: additive_development_spec.md#1-適用条件いつ差分開発として-feature-を使うか-dlid-7mman45bq4r2 "ce26fe1673d7 DLID-7mman45bq4r2"
[frontmatter-format]: frontmatter_format.md "867507803b4a DLID-jtc4qnjwbdxf"
[frontmatter-format-1-1]: frontmatter_format.md#11-要件定義書設計書markdown-dlid-k0zm5s43evq4 "a250b8bc4909 DLID-k0zm5s43evq4"
[error-classification-spec-3]: error_classification_spec.md#3-分類-dlid-6xpqvaspw0tv "0b68837a2270 DLID-6xpqvaspw0tv"
[document-style-guide-5-3]: document_style_guide.md#53-文書の中の節項目を指す参照-dl-81erxw "cd733035f6b8 dl-81erxw"
[dl-xbxsg4]: document_style_guide.md#見出しの書き方-dl-xbxsg4 "f7318e93aea1 dl-xbxsg4"
