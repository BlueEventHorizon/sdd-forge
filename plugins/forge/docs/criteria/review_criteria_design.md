---
doc_link_id: DLID-0zyw4hj937y9
---

# design レビュー基準 DLID-nn6q8w6wjj17

> SoT: [review_priorities_spec.md][review-priorities-spec]
> 重大度判定 / グレーゾーン許容範囲は委譲先 principles 側を参照すること。本ファイルは判断を持たない。
> severity は委譲先 principles の重大度カタログから取得する ([review_priorities_spec.md 重大度の SoT][DLID-f90s4ys839cy])。

## 1. SSOT参照 DLID-ewtb84tz9xk9

P1 で照合すべき委譲先文書一覧。各文書は「規範本体 + 重大度カタログ (拡充済み)」を保持する SoT である。複数文書間の優先順位は「プロジェクト固有 > 内蔵」とする ([review_priorities_spec.md SoT の優先順位][DLID-g8682pfvd8mq])。

| priority | path                                                                                 | doc_type   | 役割                                                                                                                                                                                                                                                 |
| -------- | ------------------------------------------------------------------------------------ | ---------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| P1       | [spec_design_boundary_spec.md][spec-design-boundary-spec]                            | principles | 要件と設計の境界 (What/How 境界、[カテゴリ別ガイド][DLID-hfsjyr16jnhr] / [グレーゾーン許容範囲][DLID-vnhcmf5afb17]、規範本体 + 重大度カタログ)                                                                                                       |
| P1       | [design_principles_spec.md][design-principles-spec]                                  | principles | 設計原則 (定量目標の扱い / よくある失敗パターン / 記載してはいけない内容、規範本体 + 重大度カタログ)                                                                                                                                                 |
| P1       | [design_method.md][design-method]                                                    | method     | 設計の手順と成果物 (成果物の定義。severity は [design_principles_spec.md の重大度カタログ（成果物）][DLID-agb0ykss1erj] を参照)                                                                                                                      |
| P1       | [additive_development_spec.md][additive-development-spec]                            | principles | 追加開発ワークフロー (`feature_type: temporary-feature` 文書の判定基準 [適用条件][DLID-7mman45bq4r2] / [旧仕様の置き換え][DLID-rx6fnkscmxnf] / P2 矛盾除外規定の前提を提供)                                                                          |
| P1       | [frontmatter_format.md][frontmatter-format]                                          | format     | frontmatter キー定義 (`feature_type`/`doc_status`/`spec_type` の値域・付与対象・解除条件)                                                                                                                                                            |
| P1       | [adr_format.md][adr-format]                                                          | format     | ADR 書式 (ファイルの構成・決定の節の構成・否決の書き方。severity は宣言しない)                                                                                                                                                                       |
| P1       | [adr_principles_spec.md][adr-principles-spec]                                        | principles | ADR 運用 (書く対象・吟味の基準・可変性・否決の書き方、規範本体 + 重大度カタログ)                                                                                                                                                                     |
| P1       | [document_style_guide.md][document-style-guide]                                      | format     | 文書スタイル規約 ([文書参照記法][DLID-66d72jzybx1j] / [関連文書セクション][DLID-01xd440jn190] / [用語][DLID-dgkks0jxv46c]。規範本体。severity は [review_priorities_spec.md 文書参照の重大度][DLID-dg3kght5a0w7]・[用語の重大度][DLID-bqrt4frqaxj4]) |
| P1       | [deterministic_generation_spec.md][deterministic-generation-spec]                    | principles | 決定論的な生成物の作り手 (AI が組み立てる生成物・検査の置き場・適用しない場面、規範本体 + [重大度カタログ][DLID-axndvsqatjb8])                                                                                                                       |
| P1       | `(query-db-rules: "設計レビューに関するプロジェクト固有のアーキテクチャ・設計規約")` | rules      | プロジェクト固有のアーキテクチャ・設計規約 (存在する場合のみ、規範本体 + 重大度カタログ)                                                                                                                                                             |
| P2       | target ファイル内部 + 関連要件定義書                                                 | specs      | 矛盾検出 (target ファイル内部の相反記述 + 関連 REQ との整合性を突合。追加 feature 除外規定は §2 P2 節を参照)                                                                                                                                         |
| P3       | [spec_priorities_spec.md][spec-priorities-spec]                                      | principles | 不要な複雑化判定 ([主目的にしてはいけないもの][DLID-2sm20c4wkebx] / [倒錯パターン][DLID-5qwy79z8q3p1]、Yes/No 判定原則)                                                                                                                              |

委譲先ルールが未整備の場合は forge 内蔵ルールへフォールバックする。`(query-db-rules: "設計レビューに関するプロジェクト固有のアーキテクチャ・設計規約")` の解決結果が 0 件の場合は P1 を内蔵 principles のみで構成する。

## 2. チェック順 DLID-m1g06w2rhhgp

種別ごとに「どの委譲先文書から先に読むか」の順序。規範本体は再掲しない:

1. **P1 ルール合致**: [spec_design_boundary_spec.md][spec-design-boundary-spec] (What/How 境界 / [カテゴリ別ガイド][DLID-hfsjyr16jnhr]) → [design_principles_spec.md][design-principles-spec] (設計原則 / 失敗パターン) → [design_method.md][design-method] (成果物) → [deterministic_generation_spec.md][deterministic-generation-spec] (対象が生成物の作り手・検査を設計しているとき) → プロジェクト固有アーキテクチャ規約 (`(query-db-rules: "設計レビューに関するプロジェクト固有のアーキテクチャ・設計規約")` のうち存在するもの) の順で対象設計書と照合する
   - **基本要件と基本設計**: [design_method.md 基本要件と基本設計][dl-5xqw0w] に従い、対象設計書が基本要件を満たし、基本設計に従っているかを、充足の宣言の有無にかかわらず照合する
   - **要件と設計の対応**: [design_method.md 要件の参照][dl-yrgrx8] に従い、対象設計書の充足の宣言を、要件の節と設計の節の両方を読んで照合する。宣言は表示されないコメントの行だが、設計書の原文には書かれているので、原文を読む。次の 3 つを見る。(1) 誤りと余分: 違う要件、または満たしていない要件を宣言していないか。(2) 抜け: 満たしているのに、宣言が抜けていないか。(3) 一部だけの充足: 要件の節の項目のうち、どの設計にも満たされていないものが無いか。宣言があることを、要件のすべてが満たされた証拠にしない。severity は [design_principles_spec.md の重大度カタログ（成果物）][DLID-agb0ykss1erj] に従う
   - **追加 feature 文書の frontmatter 必須**: 対象が追加 feature の設計書 (判定基準: [additive_development_spec.md 適用条件][DLID-7mman45bq4r2]) の場合、[frontmatter_format.md 要件・設計のマーカー][DLID-k0zm5s43evq4] が定義する `feature_type: temporary-feature` frontmatter が文書先頭に付与されているか照合する。欠如時の severity は [design_principles_spec.md の重大度カタログ（追加 feature 用 frontmatter）][DLID-tg0r1w833qbz] に従う (本ファイルは severity を宣言しない)
   - **文書参照・用語**: [document_style_guide.md 文書参照記法][DLID-66d72jzybx1j]・[関連文書の節の禁止][DLID-01xd440jn190]・[用語][DLID-dgkks0jxv46c] と照合し、対象設計書が他文書へ張る参照の記法と、用語の表記を確認する。severity は、文書参照は [review_priorities_spec.md 文書参照の重大度][DLID-dg3kght5a0w7]、用語は [review_priorities_spec.md 用語の重大度][DLID-bqrt4frqaxj4] に従う
   - **ADR 運用**: target ファイルに ADR (`ADR-*.md`) が含まれる場合、[adr_format.md][adr-format] のファイルの構成と照合する。あわせて、否決された旧い決定の本文・誤った理由が残っていないか、別の ADR・失効の印・別のファイルで否決を扱っていないか、同じ feature の ADR が複数のファイルに分かれていないか、棄却理由に依拠する前提が書かれているかを確認する。また、対象設計書の変更が設計判断の転換 (選択肢 A → B) を含むのに、対応する ADR の新規作成・更新が伴わない場合も指摘する。severity はいずれも [adr_principles_spec.md の重大度カタログ][DLID-cnjkzn06efrj] に従う
2. **P2 矛盾・齟齬**: target ファイル内部の相反記述 (コンポーネント定義 / データフロー / インターフェース等) を突き合わせ、関連要件定義書 (`.doc_structure.yaml` の doc_type `requirement`) との整合性も併せて確認する (不足・欠落は P2 対象外)
   - **追加 feature 除外規定**: target が追加 feature の設計書 (frontmatter `feature_type: temporary-feature`) の場合、旧仕様 (既存の設計書・要件定義書・計画書・コード) との相反記述は **差分宣言として意図的なもの** であり P2 矛盾扱いしない ([additive_development_spec.md 旧仕様の置き換え][DLID-rx6fnkscmxnf]「差分開発の要件定義書・設計書はその対象範囲における現在の仕様であり、旧仕様の記述は置き換わっている」)。P2 対象は target 内部の設計矛盾、または対応する追加 feature の要件定義書・他の追加 feature 設計書との矛盾に限定する
   - **doc_status 除外規定**: target が `doc_status: not_implemented` を持つ場合 ([frontmatter_format.md doc_status][DLID-t8x7fvx8m2b7])、同文書が前提とする「まだ実装・設計されていない依存先」との齟齬は、宣言された未完了の依存先に限り P2 矛盾扱いしない。ただし、依存先の機構が既に実装・設計済みであることが確認できる場合 (対応する設計書・実装コードの存在等)、doc_status の削除し忘れとして所見報告する (severity は [review_priorities_spec.md 該当なしの重大度][dl-wkj9ww] に従う)。`doc_status: draft` を持つ場合も、通常どおりレビューする (draft は内容の完成度を免除するマーカーではなく、レビュー未了である事実の宣言に過ぎないため、P2 矛盾判定そのものは除外しない)
3. **P3 不要な複雑化**: [spec_priorities_spec.md 主目的にしてはいけないもの][DLID-2sm20c4wkebx] / [spec_priorities_spec.md 倒錯パターン][DLID-5qwy79z8q3p1] を参照し、より少ない要素で同じ目的を達成できる代替案の有無を Yes/No で判定する

## 3. 判定ルール DLID-e7ps4egzqzbe

| 指摘                                                                  | 扱い                                                                                                                                                                                                               |
| --------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| 規範に違反している                                                    | 指摘として扱う。直し方に確信がある (副作用が限定的) なら直し、無ければ利用者に示して採否を得る                                                                                                                     |
| 当たる規定がどの規範文書にも無いが、指す問題が対象に実在する          | 指摘として扱う。根拠に、当たる規定が無いことと、何がなぜ問題かを書く ([review_priorities_spec.md 規定が無い問題][DLID-87csh9eqpyq5])。severity は [review_priorities_spec.md 該当なしの重大度][dl-wkj9ww] から選ぶ |
| false positive / グレーゾーン許容範囲内 (principles の許容範囲に該当) | 退ける                                                                                                                                                                                                             |
| 対象を読んでも判断が難しく、人間の判断が要る                          | 直さず、利用者に示して採否を得る                                                                                                                                                                                   |

[review-priorities-spec]: ../review_priorities_spec.md "41b7cf0ba5d1 DLID-dcec6pr177c9"
[DLID-87csh9eqpyq5]: ../review_priorities_spec.md#4-当たる規定が無い問題の扱い-dlid-87csh9eqpyq5 "1d29dfa7f5b1 DLID-87csh9eqpyq5"
[DLID-dg3kght5a0w7]: ../review_priorities_spec.md#23-重大度カタログ文書参照-dlid-dg3kght5a0w7 "1a8dd3458677 DLID-dg3kght5a0w7"
[DLID-f90s4ys839cy]: ../review_priorities_spec.md#22-severity-の-sot-は委譲先-principles-mandatory-dlid-f90s4ys839cy "a88344f04b20 DLID-f90s4ys839cy"
[spec-design-boundary-spec]: ../spec_design_boundary_spec.md "9bf6b0817b9e DLID-h9h90g9wcy8f"
[design-principles-spec]: ../design_principles_spec.md "b882944182e7 DLID-061pwjejh6yc"
[design-method]: ../design_method.md "3a9997495ff9 DLID-pdvdjb49qpr4"
[dl-5xqw0w]: ../design_method.md#25-基本要件と基本設計 "28bd779f91c1 dl-5xqw0w"
[dl-yrgrx8]: ../design_method.md#24-要件の参照-dl-yrgrx8 "6c80562ff4b2 dl-yrgrx8"
[additive-development-spec]: ../additive_development_spec.md "755fb7f9f467 DLID-cyrk9xr8vcap"
[DLID-rx6fnkscmxnf]: ../additive_development_spec.md#2-実装期間中の旧仕様の置き換え-dlid-rx6fnkscmxnf "8898b4c2a479 DLID-rx6fnkscmxnf"
[DLID-7mman45bq4r2]: ../additive_development_spec.md#1-適用条件いつ差分開発として-feature-を使うか-dlid-7mman45bq4r2 "e5d44d66e500 DLID-7mman45bq4r2"
[frontmatter-format]: ../frontmatter_format.md "661251ff504d DLID-jtc4qnjwbdxf"
[DLID-t8x7fvx8m2b7]: ../frontmatter_format.md#2-doc_status文書のライフサイクル状態マーカー-dlid-t8x7fvx8m2b7 "57491e78478a DLID-t8x7fvx8m2b7"
[adr-format]: ../adr_format.md "ea122514e390 DLID-ns59za8fens1"
[adr-principles-spec]: ../adr_principles_spec.md "c980fa6e61cf DLID-45wzpggz1set"
[document-style-guide]: ../document_style_guide.md "de48ae911e3b DLID-c59znr7b8f56"
[DLID-66d72jzybx1j]: ../document_style_guide.md#5-文書参照記法-mandatory-dlid-66d72jzybx1j "9aa9a4092f87 DLID-66d72jzybx1j"
[deterministic-generation-spec]: ../deterministic_generation_spec.md "75383cc8c6d8 DLID-tm2m7nv23dqd"
[spec-priorities-spec]: ../spec_priorities_spec.md "09368fa450b8 DLID-f9ny9e932trv"
[DLID-2sm20c4wkebx]: ../spec_priorities_spec.md#3-主目的にしてはいけないもの-critical-dlid-2sm20c4wkebx "0b30c2a0cfcb DLID-2sm20c4wkebx"
[DLID-5qwy79z8q3p1]: ../spec_priorities_spec.md#4-典型的な倒錯パターン-dlid-5qwy79z8q3p1 "b7d3a8ea6fcd DLID-5qwy79z8q3p1"
[DLID-hfsjyr16jnhr]: ../spec_design_boundary_spec.md#3-カテゴリ別ガイド-dlid-hfsjyr16jnhr "b57e8d1d6ebc DLID-hfsjyr16jnhr"
[DLID-vnhcmf5afb17]: ../spec_design_boundary_spec.md#5-グレーゾーン許容範囲-dlid-vnhcmf5afb17 "b22ddb5599a1 DLID-vnhcmf5afb17"
[DLID-01xd440jn190]: ../document_style_guide.md#8-関連文書セクションを置かない-dlid-01xd440jn190 "4234acf7962e DLID-01xd440jn190"
[DLID-dgkks0jxv46c]: ../document_style_guide.md#9-用語-dlid-dgkks0jxv46c "280cac5b3104 DLID-dgkks0jxv46c"
[DLID-bqrt4frqaxj4]: ../review_priorities_spec.md#24-重大度カタログ用語-dlid-bqrt4frqaxj4 "de2fb18fca2f DLID-bqrt4frqaxj4"
[DLID-axndvsqatjb8]: ../deterministic_generation_spec.md#8-重大度カタログ-dlid-axndvsqatjb8 "96d389b1a872 DLID-axndvsqatjb8"
[dl-wkj9ww]: ../review_priorities_spec.md#25-重大度カタログ該当なし-mandatory-dl-wkj9ww "b44bbd30b145 dl-wkj9ww"
[DLID-k0zm5s43evq4]: ../frontmatter_format.md#11-要件定義書設計書markdown-dlid-k0zm5s43evq4 "a250b8bc4909 DLID-k0zm5s43evq4"
[DLID-g8682pfvd8mq]: ../review_priorities_spec.md#53-複数-sot-間の優先順位-dlid-g8682pfvd8mq "77af97064f69 DLID-g8682pfvd8mq"
[DLID-agb0ykss1erj]: ../design_principles_spec.md#成果物-dlid-agb0ykss1erj "2ac980657ab0 DLID-agb0ykss1erj"
[DLID-tg0r1w833qbz]: ../design_principles_spec.md#追加-feature-用-frontmatter-dlid-tg0r1w833qbz "d325ae7a759e DLID-tg0r1w833qbz"
[DLID-cnjkzn06efrj]: ../adr_principles_spec.md#重大度カタログ-dlid-cnjkzn06efrj "8320d15dde62 DLID-cnjkzn06efrj"
