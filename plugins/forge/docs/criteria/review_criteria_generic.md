---
doc_link_id: DLID-wm7t1emetwbx
---

# generic レビュー基準 DLID-1d22mabn3k7z

> SoT: [review_priorities_spec.md][review-priorities-spec]
> 重大度判定 / グレーゾーン許容範囲は委譲先 principles 側を参照すること。本ファイルは判断を持たない。
> severity は委譲先 principles の重大度カタログから取得する ([review_priorities_spec.md 重大度の SoT][DLID-f90s4ys839cy])。

## 1. SSOT参照 DLID-63wpw8s262ay

P1 で照合すべき委譲先文書一覧。各文書は「規範本体 + 重大度カタログ (拡充済み)」を保持する SoT である。複数文書間の優先順位は「プロジェクト固有 > 内蔵」とする ([review_priorities_spec.md SoT の優先順位][DLID-g8682pfvd8mq])。

| priority | path                                                                         | doc_type   | 役割                                                                                                                                                                                                                                                                                                             |
| -------- | ---------------------------------------------------------------------------- | ---------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| P1       | [document_style_guide.md][document-style-guide]                              | format     | 文書スタイル規約 (タグ用法 / 見出し / 表記揺れ / [文書参照記法][DLID-66d72jzybx1j] / [用語][DLID-dgkks0jxv46c]等の内蔵 format。規範本体。文書参照の severity は [review_priorities_spec.md 文書参照の重大度][DLID-dg3kght5a0w7]、用語の severity は [review_priorities_spec.md 用語の重大度][DLID-bqrt4frqaxj4]) |
| P1       | `(query-db-rules: "文書レビュー全般に関するプロジェクト固有の文書記述規約")` | rules      | プロジェクト固有 文書記述ルール (規範本体 + 重大度カタログ)                                                                                                                                                                                                                                                      |
| P1       | [error_classification_spec.md][error-classification-spec]                    | principles | エラーの定義・分類（回復可能・回復不能）・原因の扱い (規範本体 + 重大度カタログ)                                                                                                                                                                                                                                 |
| P2       | target ファイル内部 + 関連文書間の整合性チェック対象                         | specs      | 矛盾検出 (用語不一致 / 重複記述等の相反のみ。漏れ・欠落は P2 対象外)                                                                                                                                                                                                                                             |
| P3       | [spec_priorities_spec.md][spec-priorities-spec]                              | principles | 不要な複雑化判定 ([主目的にしてはいけないもの][DLID-2sm20c4wkebx] / [倒錯パターン][DLID-5qwy79z8q3p1]、Yes/No 判定原則)                                                                                                                                                                                          |

委譲先ルールが未整備の場合は forge 内蔵ルールへフォールバックする。`(query-db-rules: "文書レビュー全般に関するプロジェクト固有の文書記述規約")` の解決結果が 0 件の場合も、内蔵の [document_style_guide.md][document-style-guide] だけで P1 の照合が成立する。

## 2. チェック順 DLID-wn2atcngzmcv

種別ごとに「どの委譲先文書から先に読むか」の順序。規範本体は再掲しない:

1. **P1 文書スタイル合致**: [document_style_guide.md][document-style-guide] を Read し、対象文書のタグ用法 / 見出し階層 / 表記揺れ等を照合する
2. **P1 プロジェクト固有 rules 合致**: `(query-db-rules: "文書レビュー全般に関するプロジェクト固有の文書記述規約")` の解決結果 (存在する場合) を Read し、プロジェクト固有の文書記述ルールと対象を照合する
3. **P1 エラーの扱い**: 対象がエラーの扱いを定めている場合、[error_classification_spec.md][error-classification-spec] を Read し、規範と照合する (握りつぶし / 判定できる事象のエラー化 / 原因ごとの値)
4. **P2 矛盾・齟齬**: target ファイル内部、および P1 で参照した関連文書間で、同一概念への相反記述 (用語不一致 / 重複記述等) を突き合わせる (不足・欠落は P2 対象外)
5. **P3 不要な複雑化**: [spec_priorities_spec.md 主目的にしてはいけないもの][DLID-2sm20c4wkebx] / [spec_priorities_spec.md 倒錯パターン][DLID-5qwy79z8q3p1] を参照し、より少ない要素で同じ目的を達成できる代替案の有無を Yes/No で判定する

## 3. 判定ルール DLID-ygkp2zrfehc0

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
[document-style-guide]: ../document_style_guide.md "de48ae911e3b DLID-c59znr7b8f56"
[error-classification-spec]: ../error_classification_spec.md "1682df41eccc DLID-5ykqs19cdbks"
[spec-priorities-spec]: ../spec_priorities_spec.md "09368fa450b8 DLID-f9ny9e932trv"
[DLID-2sm20c4wkebx]: ../spec_priorities_spec.md#3-主目的にしてはいけないもの-critical-dlid-2sm20c4wkebx "0b30c2a0cfcb DLID-2sm20c4wkebx"
[DLID-5qwy79z8q3p1]: ../spec_priorities_spec.md#4-典型的な倒錯パターン-dlid-5qwy79z8q3p1 "b7d3a8ea6fcd DLID-5qwy79z8q3p1"
[DLID-66d72jzybx1j]: ../document_style_guide.md#5-文書参照記法-mandatory-dlid-66d72jzybx1j "9aa9a4092f87 DLID-66d72jzybx1j"
[DLID-dgkks0jxv46c]: ../document_style_guide.md#9-用語-dlid-dgkks0jxv46c "280cac5b3104 DLID-dgkks0jxv46c"
[DLID-bqrt4frqaxj4]: ../review_priorities_spec.md#24-重大度カタログ用語-dlid-bqrt4frqaxj4 "de2fb18fca2f DLID-bqrt4frqaxj4"
[dl-wkj9ww]: ../review_priorities_spec.md#25-重大度カタログ該当なし-mandatory-dl-wkj9ww "b44bbd30b145 dl-wkj9ww"
[DLID-g8682pfvd8mq]: ../review_priorities_spec.md#53-複数-sot-間の優先順位-dlid-g8682pfvd8mq "77af97064f69 DLID-g8682pfvd8mq"
