---
doc_link_id: DLID-e9tn4760zpw5
---

# uxui レビュー基準 DLID-j336y8qdsy3k

> SoT: [review_priorities_spec.md][review-priorities-spec]
> 重大度判定 / グレーゾーン許容範囲は委譲先 principles 側を参照すること。本ファイルは判断を持たない。
> severity は委譲先 principles の重大度カタログから取得する ([review_priorities_spec.md §2.2][DLID-f90s4ys839cy])。
> uxui 種別の主要 SoT (HIG / プロジェクト固有デザインシステム規約) は当面未整備のため、暫定的に [document_style_guide.md][document-style-guide] + プロジェクト固有 rules で代替する（内蔵ルールへのフォールバック）。

## 1. SSOT参照 DLID-h91yy7cte039

P1 で照合すべき委譲先文書一覧。各文書は「規範本体 + 重大度カタログ (拡充済み or 拡充予定)」を保持する SoT である。複数文書間の優先順位は「プロジェクト固有 > 内蔵」とする ([review_priorities_spec.md §5.3][DLID-g8682pfvd8mq])。

| priority | path                                                                                       | doc_type   | 役割                                                                                                                                                                       |
| -------- | ------------------------------------------------------------------------------------------ | ---------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| P1       | Apple HIG (`https://developer.apple.com/design/human-interface-guidelines/`)               | rules      | プラットフォーム必須要件の規範本体 (URL 参照。uxui 専用 principles 整備までの暫定。重大度カタログは未整備)                                                                 |
| P1       | `(query-db-rules: "UI/UXレビューに関するプロジェクト固有のデザインシステム・HIG準拠規約")` | rules      | プロジェクト固有デザインシステム・HIG 準拠規約 (整備状況はプロジェクトごとに異なる。未整備時は内蔵フォールバックへ)                                                        |
| P1       | [document_style_guide.md][document-style-guide]                                            | format     | フォールバック先。uxui 専用 principles が整備されるまでの暫定的な文書スタイル規範                                                                                          |
| P2       | target ファイル内部 + 関連要件・設計書                                                     | specs      | 矛盾検出 (target ファイル内および関連要件・設計書との相反記述を突合)                                                                                                       |
| P3       | [spec_priorities_spec.md][spec-priorities-spec]                                            | principles | 不要な複雑化判定 ([§3][DLID-2sm20c4wkebx] 主目的にしてはいけないもの / [§4][DLID-5qwy79z8q3p1] 倒錯パターン参照。Yes/No 判定原則 + [§8][DLID-hx44sczxqdw7] 重大度カタログ) |

委譲先ルールが未整備の場合は forge 内蔵ルールへフォールバックする。

## 2. チェック順 DLID-vymdmf5grfz6

種別ごとに「どの委譲先文書から先に読むか」の順序。規範本体は再掲しない:

1. **P1 ルール合致**: Apple HIG (URL) → `(query-db-rules: "UI/UXレビューに関するプロジェクト固有のデザインシステム・HIG準拠規約")` (未整備時はスキップ) → [document_style_guide.md][document-style-guide] (フォールバック) の順で対象 uxui 文書 (デザイントークン・UI コンポーネント・画面・UX 評価を扱う文書、および設計書の UI 設計) と照合する
2. **P2 矛盾・齟齬**: target ファイル内部および関連要件・設計書との間で、同一対象への相反記述 (デザイントークン定義 / コンポーネント仕様 / 画面要件 / インタラクション規定等) を突き合わせる (不足・欠落は P2 対象外)
3. **P3 不要な複雑化**: [spec_priorities_spec.md][spec-priorities-spec] を参照し、より少ない要素 (トークン / コンポーネント / 階層 / バリエーション) で同じ目的を達成できる代替案の有無を Yes/No で判定する

## 3. 判定ルール DLID-9vhfq2kspkkw

| 所見                                                                  | 評価                                                                                                                                                                                            |
| --------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 規範に違反している                                                    | `valid` とする。修正を責任を持って実行できるか (副作用が限定的か) は `fix_confident` で述べる                                                                                                   |
| 当たる規定がどの規範文書にも無いが、指す問題が対象に実在する          | `valid` とする。`reason` に、当たる規定が無いことと、何がなぜ問題かを書く ([review_priorities_spec.md §4][DLID-87csh9eqpyq5])。severity は [review_priorities_spec.md §2.5][dl-wkj9ww] から選ぶ |
| false positive / グレーゾーン許容範囲内 (principles の許容範囲に該当) | `invalid` とする                                                                                                                                                                                |
| 対象を読んでも判断が難しく、人間の判断が要る                          | `valid` とし、`confidence` と `fix_confident` を低い側で述べる。本体が提示して採否を得る                                                                                                        |

[review-priorities-spec]: ../review_priorities_spec.md "23edd25f3e57 DLID-dcec6pr177c9"
[DLID-87csh9eqpyq5]: ../review_priorities_spec.md#4-当たる規定が無い問題の扱い-dlid-87csh9eqpyq5 "a1b2fcb88eb4 DLID-87csh9eqpyq5"
[DLID-f90s4ys839cy]: ../review_priorities_spec.md#22-severity-の-sot-は委譲先-principles-mandatory-dlid-f90s4ys839cy "294e21fbbbf2 DLID-f90s4ys839cy"
[document-style-guide]: ../document_style_guide.md "394f9b3256e1 DLID-c59znr7b8f56"
[spec-priorities-spec]: ../spec_priorities_spec.md "2ccb7922fc5b DLID-f9ny9e932trv"
[DLID-2sm20c4wkebx]: ../spec_priorities_spec.md#3-主目的にしてはいけないもの-critical-dlid-2sm20c4wkebx "0b30c2a0cfcb DLID-2sm20c4wkebx"
[DLID-5qwy79z8q3p1]: ../spec_priorities_spec.md#4-典型的な倒錯パターン-dlid-5qwy79z8q3p1 "b7d3a8ea6fcd DLID-5qwy79z8q3p1"
[dl-wkj9ww]: ../review_priorities_spec.md#25-重大度カタログ該当なし-mandatory-dl-wkj9ww "9def6888f688 dl-wkj9ww"
[DLID-g8682pfvd8mq]: ../review_priorities_spec.md#53-複数-sot-間の優先順位-dlid-g8682pfvd8mq "7f0f24702cd5 DLID-g8682pfvd8mq"
[DLID-hx44sczxqdw7]: ../spec_priorities_spec.md#8-重大度カタログ-dlid-hx44sczxqdw7 "2245a10fc736 DLID-hx44sczxqdw7"
