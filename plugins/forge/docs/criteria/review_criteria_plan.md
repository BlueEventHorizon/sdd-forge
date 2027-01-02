---
doc_link_id: DLID-31c3mp46a5p2
---

# plan レビュー基準 DLID-yk277h9z9t3b

> SoT: [review_priorities_spec.md][review-priorities-spec]
> 重大度判定 / グレーゾーン許容範囲は委譲先 principles 側を参照すること。本ファイルは判断を持たない。
> severity は委譲先 principles の重大度カタログから取得する ([review_priorities_spec.md 重大度の SoT][DLID-f90s4ys839cy])。

## 1. SSOT参照 DLID-n3jvsdm4v0j1

P1 で照合すべき委譲先文書一覧。各文書は「規範本体 + 重大度カタログ (拡充済み)」を保持する SoT である。複数文書間の優先順位は「プロジェクト固有 > 内蔵」とする ([review_priorities_spec.md SoT の優先順位][DLID-g8682pfvd8mq])。

| priority | path                                                                                     | doc_type   | 役割                                                                                                                                                                                       |
| -------- | ---------------------------------------------------------------------------------------- | ---------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| P1       | [plan_principles_spec.md][plan-principles-spec]                                          | principles | タスク粒度 / 受け入れ基準 / 「やるべき内容」記載原則 / 必読のフィールド / 設計の節の指し方 / タスクグループ / 並列実行可能タスク / 暗黙依存 / トレーサビリティ (規範本体 + 重大度カタログ) |
| P1       | [strategy_principles_spec.md][strategy-principles-spec]                                  | principles | 現行の実装を起点にしているか。新しく作るものに、同じ役割を探した記録があるか (規範本体 + [重大度カタログ][dl-33xp9c])                                                                      |
| P1       | [additive_development_spec.md][additive-development-spec]                                | principles | 追加開発ワークフロー（[旧仕様の置き換え][DLID-rx6fnkscmxnf]、P2 矛盾除外規定の前提）                                                                                                       |
| P1       | `(query-db-rules: "計画書レビューに関するプロジェクト固有の依存関係・ワークフロー規約")` | rules      | プロジェクト固有の依存関係・ワークフロー規約 (規範本体 + 重大度カタログ、query-db-rules で動的解決)                                                                                        |
| P1       | 関連設計書・要件定義書 (`.doc_structure.yaml` の doc_type `design` / `requirement`)      | specs      | 計画書が参照する関連設計書・要件定義書 (依存関係ルール、規範本体 + 重大度カタログ)                                                                                                         |
| P2       | target plan.json 内部 + 関連設計書・要件定義書との整合性チェック対象                     | specs      | 矛盾検出 (タスク内容と要件・設計の相反記述、P1 で参照した設計書・要件定義書 + target plan.json 間の突合。追加 feature 除外規定は §2 P2 節を参照)                                           |
| P3       | [spec_priorities_spec.md][spec-priorities-spec]                                          | principles | 不要な複雑化判定 ([主目的にしてはいけないもの][DLID-2sm20c4wkebx] / [倒錯パターン][DLID-5qwy79z8q3p1]、Yes/No 判定原則 + [重大度カタログ][DLID-hx44sczxqdw7])                              |

委譲先ルールが未整備の場合は forge 内蔵ルールへフォールバックする。

## 2. チェック順 DLID-a05t66c2p4ec

種別ごとに「どの委譲先文書から先に読むか」の順序。規範本体は再掲しない:

1. **P1 ルール合致**: [plan_principles_spec.md][plan-principles-spec] → 関連設計書・要件定義書 → `(query-db-rules: "計画書レビューに関するプロジェクト固有の依存関係・ワークフロー規約")` (プロジェクト固有の依存関係・ワークフロー規約) の順で対象 plan.json と照合する (タスク内容の原則 → 要件・設計との対応 → プロジェクト固有 rules。JSON 構造・必須フィールドは計画書生成 script が保証するため対象外)
   - **現行の実装との突き合わせ**: タスクが新しく作るものについて、実装戦略書（タスクの `required_files` にある）の記録と現行のコードを読み、同じ役割の実装が無いかを確かめて、[strategy_principles_spec.md][strategy-principles-spec] と照合する
   - **追加 feature 判定**: [計画書の種別判定][DLID-ec9yzsk5466p]に従う。計画書には frontmatter を付与しないため、その欠如を指摘しない
2. **P2 矛盾・齟齬**: P1 で参照した設計書・要件定義書と target plan.json 内部の間で、同一対象への相反記述 (タスク内容と要件・設計の矛盾、タスク間の依存順序矛盾、タスク内部の自己矛盾等) を突き合わせる (不足・欠落は P2 対象外で P1 ルール照合に委ねる)
   - **追加 feature 除外規定**: target が追加 feature の計画書の場合、旧仕様 (既存の計画書・設計書・要件定義書・コード) との相反記述は **差分宣言として意図的なもの** であり P2 矛盾扱いしない ([additive_development_spec.md 旧仕様の置き換え][DLID-rx6fnkscmxnf]「差分開発の要件定義書・設計書はその対象範囲における現在の仕様であり、旧仕様の記述は置き換わっている」)。P2 対象は target 内部のタスク矛盾・依存順序矛盾、または対応する追加 feature の要件定義書・設計書との矛盾に限定する
3. **P3 不要な複雑化**: [spec_priorities_spec.md 主目的にしてはいけないもの][DLID-2sm20c4wkebx] / [spec_priorities_spec.md 倒錯パターン][DLID-5qwy79z8q3p1] を参照し、より少ない要素 (タスク・依存・フェーズ) で同じ目的を達成できる代替案の有無、および倒錯パターンの有無を Yes/No で判定する。タスクの過剰分割は、P1 の [plan_principles_spec.md「タスクの粒度」][DLID-r8sd382mhd5n] で照合する

## 3. 判定ルール DLID-8yw9833k97tn

| 指摘                                                                  | 扱い                                                                                                                                                                                                               |
| --------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| 規範に違反している                                                    | 指摘として扱う。直し方に確信がある (副作用が限定的) なら直し、無ければ利用者に示して採否を得る                                                                                                                     |
| 当たる規定がどの規範文書にも無いが、指す問題が対象に実在する          | 指摘として扱う。根拠に、当たる規定が無いことと、何がなぜ問題かを書く ([review_priorities_spec.md 規定が無い問題][DLID-87csh9eqpyq5])。severity は [review_priorities_spec.md 該当なしの重大度][dl-wkj9ww] から選ぶ |
| false positive / グレーゾーン許容範囲内 (principles の許容範囲に該当) | 退ける                                                                                                                                                                                                             |
| 対象を読んでも判断が難しく、人間の判断が要る                          | 直さず、利用者に示して採否を得る                                                                                                                                                                                   |

[review-priorities-spec]: ../review_priorities_spec.md "41b7cf0ba5d1 DLID-dcec6pr177c9"
[DLID-87csh9eqpyq5]: ../review_priorities_spec.md#4-当たる規定が無い問題の扱い-dlid-87csh9eqpyq5 "1d29dfa7f5b1 DLID-87csh9eqpyq5"
[DLID-f90s4ys839cy]: ../review_priorities_spec.md#22-severity-の-sot-は委譲先-principles-mandatory-dlid-f90s4ys839cy "a88344f04b20 DLID-f90s4ys839cy"
[plan-principles-spec]: ../plan_principles_spec.md "0b5aae5b57ed DLID-t8jcg5jkb5mj"
[DLID-r8sd382mhd5n]: ../plan_principles_spec.md#タスクの粒度-dlid-r8sd382mhd5n "44e5e535b110 DLID-r8sd382mhd5n"
[DLID-ec9yzsk5466p]: ../plan_principles_spec.md#追加-feature-の計画書-dlid-ec9yzsk5466p "058c86b07656 DLID-ec9yzsk5466p"
[strategy-principles-spec]: ../strategy_principles_spec.md "59c627bfbc25 DLID-540ak6kxrsxp"
[dl-33xp9c]: ../strategy_principles_spec.md#重大度カタログ "1f65a0480c69 dl-33xp9c"
[additive-development-spec]: ../additive_development_spec.md "755fb7f9f467 DLID-cyrk9xr8vcap"
[DLID-rx6fnkscmxnf]: ../additive_development_spec.md#2-実装期間中の旧仕様の置き換え-dlid-rx6fnkscmxnf "8898b4c2a479 DLID-rx6fnkscmxnf"
[spec-priorities-spec]: ../spec_priorities_spec.md "09368fa450b8 DLID-f9ny9e932trv"
[DLID-2sm20c4wkebx]: ../spec_priorities_spec.md#3-主目的にしてはいけないもの-critical-dlid-2sm20c4wkebx "0b30c2a0cfcb DLID-2sm20c4wkebx"
[DLID-5qwy79z8q3p1]: ../spec_priorities_spec.md#4-典型的な倒錯パターン-dlid-5qwy79z8q3p1 "b7d3a8ea6fcd DLID-5qwy79z8q3p1"
[dl-wkj9ww]: ../review_priorities_spec.md#25-重大度カタログ該当なし-mandatory-dl-wkj9ww "b44bbd30b145 dl-wkj9ww"
[DLID-g8682pfvd8mq]: ../review_priorities_spec.md#53-複数-sot-間の優先順位-dlid-g8682pfvd8mq "77af97064f69 DLID-g8682pfvd8mq"
[DLID-hx44sczxqdw7]: ../spec_priorities_spec.md#8-重大度カタログ-dlid-hx44sczxqdw7 "2245a10fc736 DLID-hx44sczxqdw7"
