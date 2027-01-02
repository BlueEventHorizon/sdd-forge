---
doc_link_id: DLID-4zxqtf2m3x6t
---

# requirement レビュー基準 DLID-xc41w976xdae

> SoT: [review_priorities_spec.md][review-priorities-spec]
> 重大度判定 / グレーゾーン許容範囲は委譲先 principles 側を参照すること。本ファイルは判断を持たない。
> severity は委譲先 principles の重大度カタログから取得する ([review_priorities_spec.md 重大度の SoT][DLID-f90s4ys839cy])。

## 1. SSOT参照 DLID-9m3kxp12y06x

P1 で照合すべき委譲先文書一覧。各文書は「規範本体 + 重大度カタログ (拡充済み)」を保持する SoT である。複数文書間の優先順位は「プロジェクト固有 > 内蔵」とする ([review_priorities_spec.md SoT の優先順位][DLID-g8682pfvd8mq])。

| priority | path                                                                               | doc_type   | 役割                                                                                                                                                                                                                                                 |
| -------- | ---------------------------------------------------------------------------------- | ---------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| P1       | [requirement_principles_spec.md][requirement-principles-spec]                      | principles | 要件定義書の定義 (責務 / 書かないもの / 存在期間 / 改訂)                                                                                                                                                                                             |
| P1       | [spec_design_boundary_spec.md][spec-design-boundary-spec]                          | principles | 要件と設計の境界 (What/How 境界、[判断基準][DLID-a6s8swg9v5g4] / [カテゴリ別ガイド][DLID-hfsjyr16jnhr] / [グレーゾーン許容範囲][DLID-vnhcmf5afb17]、規範本体 + 重大度カタログ)                                                                       |
| P1       | [requirement_format.md][requirement-format]                                        | format     | 要件定義書フォーマット ( 基本と詳細の文書・未確定事項表・必須項目等の規範本体 + 重大度カタログ)                                                                                                                                                      |
| P1       | [spec_priorities_spec.md][spec-priorities-spec]                                    | principles | 仕様優先度・非機能要件カテゴリ網羅性・主目的禁止・倒錯パターン (規範本体 + 重大度カタログ)                                                                                                                                                           |
| P1       | [additive_development_spec.md][additive-development-spec]                          | principles | 追加開発ワークフロー (`feature_type: temporary-feature` 文書の判定基準 [適用条件][DLID-7mman45bq4r2] / [旧仕様の置き換え][DLID-rx6fnkscmxnf] / P2 矛盾除外規定の前提を提供)                                                                          |
| P1       | [frontmatter_format.md][frontmatter-format]                                        | format     | frontmatter キー定義 (`feature_type`/`doc_status`/`spec_type` の値域・付与対象・解除条件)                                                                                                                                                            |
| P1       | [document_style_guide.md][document-style-guide]                                    | format     | 文書スタイル規約 ([文書参照記法][DLID-66d72jzybx1j] / [関連文書セクション][DLID-01xd440jn190] / [用語][DLID-dgkks0jxv46c]。規範本体。severity は [review_priorities_spec.md 文書参照の重大度][DLID-dg3kght5a0w7]・[用語の重大度][DLID-bqrt4frqaxj4]) |
| P1       | `(query-db-rules: "要件レビューに関するプロジェクト固有の文書記述・仕様記述規約")` | rules      | プロジェクト固有の文書記述・仕様記述規約 (規範本体 + 重大度カタログ、query-db-rules で動的解決)                                                                                                                                                      |
| P2       | target ファイル内部 + 関連設計書との整合性チェック対象                             | specs      | 矛盾検出 (要件間の相反記述 / 関連設計書と target ファイル間の相反記述を突合。追加 feature 除外規定は §2 P2 節を参照)                                                                                                                                 |
| P3       | [spec_priorities_spec.md][spec-priorities-spec]                                    | principles | 不要な複雑化判定 ([主目的にしてはいけないもの][DLID-2sm20c4wkebx] / [倒錯パターン][DLID-5qwy79z8q3p1]、Yes/No 判定原則 + 重大度カタログ)                                                                                                             |

委譲先ルールが未整備の場合は forge 内蔵ルールへフォールバックする。`(query-db-rules: "要件レビューに関するプロジェクト固有の文書記述・仕様記述規約")` が 0 件のプロジェクトでは forge 内蔵 ([requirement_format.md][requirement-format] / [spec_priorities_spec.md][spec-priorities-spec]) のみで P1 照合を成立させる。

## 2. チェック順 DLID-ng6dkkh60wr1

要件定義書種別に合わせ「どの委譲先文書から先に読むか」の順序。規範本体は再掲しない:

1. **P1 ルール合致**: [requirement_principles_spec.md][requirement-principles-spec] (責務の逸脱・書かないものの混入) → [spec_design_boundary_spec.md][spec-design-boundary-spec] (What/How 境界 / [判断基準][DLID-a6s8swg9v5g4]) → [requirement_format.md][requirement-format] (フォーマット・必須項目・未確定事項表の構造) → [spec_priorities_spec.md][spec-priorities-spec] (非機能要件カテゴリ網羅性・主目的禁止・倒錯パターン) → `(query-db-rules: "要件レビューに関するプロジェクト固有の文書記述・仕様記述規約")` (プロジェクト固有の文書記述・仕様記述規約) の順で要件定義書本文と照合する
   - **追加 feature 文書の frontmatter 必須**: 対象が追加 feature の要件定義書 (判定基準: [additive_development_spec.md 適用条件][DLID-7mman45bq4r2]) の場合、[requirement_format.md の「追加 feature 用 frontmatter」][DLID-zxhcbgbna01e] が定義する `feature_type: temporary-feature` frontmatter が文書先頭に付与されているか照合する。欠如時の severity は [requirement_format.md の重大度カタログ][DLID-29nvbbd9e3rm] に従う (本ファイルは severity を宣言しない)
   - **文書参照・用語**: [document_style_guide.md 文書参照記法][DLID-66d72jzybx1j]・[関連文書の節の禁止][DLID-01xd440jn190]・[用語][DLID-dgkks0jxv46c] と照合し、対象要件定義書が他文書へ張る参照の記法と、用語の表記を確認する。severity は、文書参照は [review_priorities_spec.md 文書参照の重大度][DLID-dg3kght5a0w7]、用語は [review_priorities_spec.md 用語の重大度][DLID-bqrt4frqaxj4] に従う
2. **P2 矛盾・齟齬**: target ファイル内部の要件間 (要件の節への相互参照 / 用語定義 / 優先度) と、関連設計書 (`.doc_structure.yaml` の doc_type `design`) との間で、同一対象への相反記述 (機能定義 / データモデル / ビジネスゴール紐付け等) を突き合わせる (不足・欠落は P2 対象外、P1 で扱う)
   - **追加 feature 除外規定**: target が追加 feature の要件定義書 (frontmatter `feature_type: temporary-feature`) の場合、旧仕様 (既存の要件定義書・設計書・計画書・コード) との相反記述は **差分宣言として意図的なもの** であり P2 矛盾扱いしない ([additive_development_spec.md 旧仕様の置き換え][DLID-rx6fnkscmxnf]「差分開発の要件定義書・設計書はその対象範囲における現在の仕様であり、旧仕様の記述は置き換わっている」)。P2 対象は target 内部の要件間矛盾、または同 feature 内の他の追加文書 (追加 feature の設計書・計画書) との矛盾に限定する
   - **doc_status 除外規定**: target が `doc_status: not_implemented` を持つ場合 ([frontmatter_format.md doc_status][DLID-t8x7fvx8m2b7])、同文書が前提とする「まだ実装・設計されていない依存先」との齟齬は、宣言された未完了の依存先に限り P2 矛盾扱いしない。ただし、依存先の機構が既に実装・設計済みであることが確認できる場合 (対応する設計書・実装コードの存在等)、doc_status の削除し忘れとして所見報告する (severity は [review_priorities_spec.md 該当なしの重大度][dl-wkj9ww] に従う)。`doc_status: draft` を持つ場合も、通常どおりレビューする (draft は内容の完成度を免除するマーカーではなく、レビュー未了である事実の宣言に過ぎないため、P2 矛盾判定そのものは除外しない)
3. **P3 不要な複雑化**: [spec_priorities_spec.md 主目的にしてはいけないもの][DLID-2sm20c4wkebx] / [spec_priorities_spec.md 倒錯パターン][DLID-5qwy79z8q3p1] を参照し、構造品質の直接数値化・ストーリー先行等の倒錯パターン、より少ない要件で同じ目的を達成できる代替案の有無を Yes/No で判定する

## 3. 判定ルール DLID-rq073b3srn5w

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
[requirement-principles-spec]: ../requirement_principles_spec.md "aabb7dbf5c73 DLID-8y2jh2y06761"
[spec-design-boundary-spec]: ../spec_design_boundary_spec.md "9bf6b0817b9e DLID-h9h90g9wcy8f"
[requirement-format]: ../requirement_format.md "d30784564967 DLID-c13gr4qbk4vm"
[spec-priorities-spec]: ../spec_priorities_spec.md "09368fa450b8 DLID-f9ny9e932trv"
[DLID-2sm20c4wkebx]: ../spec_priorities_spec.md#3-主目的にしてはいけないもの-critical-dlid-2sm20c4wkebx "0b30c2a0cfcb DLID-2sm20c4wkebx"
[DLID-5qwy79z8q3p1]: ../spec_priorities_spec.md#4-典型的な倒錯パターン-dlid-5qwy79z8q3p1 "b7d3a8ea6fcd DLID-5qwy79z8q3p1"
[additive-development-spec]: ../additive_development_spec.md "755fb7f9f467 DLID-cyrk9xr8vcap"
[DLID-rx6fnkscmxnf]: ../additive_development_spec.md#2-実装期間中の旧仕様の置き換え-dlid-rx6fnkscmxnf "8898b4c2a479 DLID-rx6fnkscmxnf"
[DLID-7mman45bq4r2]: ../additive_development_spec.md#1-適用条件いつ差分開発として-feature-を使うか-dlid-7mman45bq4r2 "e5d44d66e500 DLID-7mman45bq4r2"
[frontmatter-format]: ../frontmatter_format.md "661251ff504d DLID-jtc4qnjwbdxf"
[DLID-t8x7fvx8m2b7]: ../frontmatter_format.md#2-doc_status文書のライフサイクル状態マーカー-dlid-t8x7fvx8m2b7 "57491e78478a DLID-t8x7fvx8m2b7"
[document-style-guide]: ../document_style_guide.md "de48ae911e3b DLID-c59znr7b8f56"
[DLID-66d72jzybx1j]: ../document_style_guide.md#5-文書参照記法-mandatory-dlid-66d72jzybx1j "9aa9a4092f87 DLID-66d72jzybx1j"
[DLID-a6s8swg9v5g4]: ../spec_design_boundary_spec.md#2-判断基準-dlid-a6s8swg9v5g4 "a6fd9b590f2f DLID-a6s8swg9v5g4"
[DLID-hfsjyr16jnhr]: ../spec_design_boundary_spec.md#3-カテゴリ別ガイド-dlid-hfsjyr16jnhr "b57e8d1d6ebc DLID-hfsjyr16jnhr"
[DLID-vnhcmf5afb17]: ../spec_design_boundary_spec.md#5-グレーゾーン許容範囲-dlid-vnhcmf5afb17 "b22ddb5599a1 DLID-vnhcmf5afb17"
[DLID-01xd440jn190]: ../document_style_guide.md#8-関連文書セクションを置かない-dlid-01xd440jn190 "4234acf7962e DLID-01xd440jn190"
[DLID-dgkks0jxv46c]: ../document_style_guide.md#9-用語-dlid-dgkks0jxv46c "280cac5b3104 DLID-dgkks0jxv46c"
[DLID-bqrt4frqaxj4]: ../review_priorities_spec.md#24-重大度カタログ用語-dlid-bqrt4frqaxj4 "de2fb18fca2f DLID-bqrt4frqaxj4"
[dl-wkj9ww]: ../review_priorities_spec.md#25-重大度カタログ該当なし-mandatory-dl-wkj9ww "b44bbd30b145 dl-wkj9ww"
[DLID-zxhcbgbna01e]: ../requirement_format.md#追加-feature-用-frontmatter-dlid-zxhcbgbna01e "56b65c33ea91 DLID-zxhcbgbna01e"
[DLID-29nvbbd9e3rm]: ../requirement_format.md#追加-feature-用-frontmatter-dlid-29nvbbd9e3rm "7915c2706546 DLID-29nvbbd9e3rm"
[DLID-g8682pfvd8mq]: ../review_priorities_spec.md#53-複数-sot-間の優先順位-dlid-g8682pfvd8mq "77af97064f69 DLID-g8682pfvd8mq"
