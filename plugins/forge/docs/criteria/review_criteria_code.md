---
doc_link_id: DLID-spgw9f5y6thy
---

# code レビュー基準 DLID-txgrjrgwkxrs

> SoT: [review_priorities_spec.md][review-priorities-spec]
> 重大度判定 / グレーゾーン許容範囲は委譲先 principles 側を参照すること。本ファイルは判断を持たない。
> severity は委譲先 principles の重大度カタログから取得する ([review_priorities_spec.md 重大度の SoT][DLID-f90s4ys839cy])。

## 1. SSOT参照 DLID-4deh3fzhm9x1

P1 で照合すべき委譲先文書一覧。各文書は「規範本体 + 重大度カタログ (拡充済み)」を保持する SoT である。複数文書間の優先順位は「プロジェクト固有 > 内蔵」とする ([review_priorities_spec.md SoT の優先順位][DLID-g8682pfvd8mq])。

| priority | path                                                                                                   | doc_type   | 役割                                                                                                                           |
| -------- | ------------------------------------------------------------------------------------------------------ | ---------- | ------------------------------------------------------------------------------------------------------------------------------ |
| P1       | `(query-db-rules: "コードレビューに関するプロジェクト固有の実装・コーディング・出力フォーマット規約")` | rules      | プロジェクト固有の実装・コーディング・出力フォーマット規約 (規範本体 + 重大度カタログ、query-db-rules で動的解決)              |
| P1       | 関連設計書 (`.doc_structure.yaml` の doc_type `design`)                                                | specs      | target に対応する関連設計書 (規範本体 + 重大度カタログ)                                                                        |
| P1       | [deterministic_generation_spec.md][deterministic-generation-spec]                                      | principles | 決定論的な生成物の作り手 (AI が組み立てる生成物・検査の置き場・適用しない場面、規範本体 + [重大度カタログ][DLID-axndvsqatjb8]) |
| P1       | [forge_anti_patterns.md][forge-anti-patterns]                                                          | principles | 内蔵のフォールバック (業界標準のアンチパターンとの照合。プロジェクト固有の規約が未整備または不十分なときに使う)                |
| P1       | [strategy_principles_spec.md「計画と実装は現行の実装を起点にする」][strategy-principles-spec]          | principles | 同じ役割の実装を並べて作っていないか (規範本体 + [重大度カタログ][dl-33xp9c])                                                  |
| P2       | 関連設計書と実装の整合性チェック対象                                                                   | specs      | 矛盾検出 (P1 で参照した設計書 + target ファイル間の相反記述を突合)                                                             |
| P3       | [review_priorities_spec.md 不要な複雑化][DLID-qr4s774n83st]                                            | principles | 不要な複雑化判定 (Yes/No 判定原則)                                                                                             |

委譲先ルールが未整備の場合は forge 内蔵ルールへフォールバックする。

## 2. チェック順 DLID-5jxvea20ckbt

種別ごとに「どの委譲先文書から先に読むか」の順序。規範本体は再掲しない:

1. **P1 ルール合致**: `(query-db-rules: "コードレビューに関するプロジェクト固有の実装・コーディング・出力フォーマット規約")` → 関連設計書 → [deterministic_generation_spec.md][deterministic-generation-spec] (対象が生成物を作る・検査するコードのとき) の順で対象コードと照合する。プロジェクト固有の規約が未整備または不十分なときは、[forge_anti_patterns.md][forge-anti-patterns] と照合する。対象が新しく作るファイル・クラス・関数は、同じ役割の実装が現行のコードに無いかを探し、[strategy_principles_spec.md][strategy-principles-spec] と照合する
2. **P2 矛盾・齟齬**: P1 で参照した設計書と target ファイル間で、同一対象への相反記述 (インターフェース定義 / データモデル / 処理フロー等) を突き合わせる (不足・欠落は P2 対象外)
3. **P3 不要な複雑化**: [review_priorities_spec.md 不要な複雑化][DLID-qr4s774n83st] の判定方法で、より少ない要素で同じ目的を達成できる代替案の有無を Yes/No で判定する

## 3. 判定ルール DLID-xye42s3bmpb8

| 指摘                                                                  | 扱い                                                                                                                                                                                                               |
| --------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| 規範に違反している                                                    | 指摘として扱う。直し方に確信がある (副作用が限定的) なら直し、無ければ利用者に示して採否を得る                                                                                                                     |
| 当たる規定がどの規範文書にも無いが、指す問題が対象に実在する          | 指摘として扱う。根拠に、当たる規定が無いことと、何がなぜ問題かを書く ([review_priorities_spec.md 規定が無い問題][DLID-87csh9eqpyq5])。severity は [review_priorities_spec.md 該当なしの重大度][dl-wkj9ww] から選ぶ |
| false positive / グレーゾーン許容範囲内 (principles の許容範囲に該当) | 退ける                                                                                                                                                                                                             |
| 対象を読んでも判断が難しく、人間の判断が要る                          | 直さず、利用者に示して採否を得る                                                                                                                                                                                   |

[review-priorities-spec]: ../review_priorities_spec.md "41b7cf0ba5d1 DLID-dcec6pr177c9"
[DLID-87csh9eqpyq5]: ../review_priorities_spec.md#4-当たる規定が無い問題の扱い-dlid-87csh9eqpyq5 "1d29dfa7f5b1 DLID-87csh9eqpyq5"
[DLID-f90s4ys839cy]: ../review_priorities_spec.md#22-severity-の-sot-は委譲先-principles-mandatory-dlid-f90s4ys839cy "a88344f04b20 DLID-f90s4ys839cy"
[deterministic-generation-spec]: ../deterministic_generation_spec.md "75383cc8c6d8 DLID-tm2m7nv23dqd"
[strategy-principles-spec]: ../strategy_principles_spec.md "59c627bfbc25 DLID-540ak6kxrsxp"
[dl-33xp9c]: ../strategy_principles_spec.md#重大度カタログ "1f65a0480c69 dl-33xp9c"
[forge-anti-patterns]: ../forge_anti_patterns.md "0936cad4044c DLID-wkh7nt1wrds7"
[DLID-axndvsqatjb8]: ../deterministic_generation_spec.md#8-重大度カタログ-dlid-axndvsqatjb8 "96d389b1a872 DLID-axndvsqatjb8"
[dl-wkj9ww]: ../review_priorities_spec.md#25-重大度カタログ該当なし-mandatory-dl-wkj9ww "b44bbd30b145 dl-wkj9ww"
[DLID-g8682pfvd8mq]: ../review_priorities_spec.md#53-複数-sot-間の優先順位-dlid-g8682pfvd8mq "77af97064f69 DLID-g8682pfvd8mq"
[DLID-qr4s774n83st]: ../review_priorities_spec.md#13-p3--不要な複雑化-dlid-qr4s774n83st "002164053373 DLID-qr4s774n83st"
