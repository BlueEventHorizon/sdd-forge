---
doc_link_id: DLID-31c3mp46a5p2
---

# plan レビュー基準 DLID-yk277h9z9t3b

> SoT: [review_priorities_spec.md][review-priorities-spec]
> 重大度判定 / グレーゾーン許容範囲は委譲先 principles 側を参照すること。本ファイルは判断を持たない。
> severity は委譲先 principles の重大度カタログから取得する ([review_priorities_spec.md §2.2][review-priorities-spec-2-2])。

## 1. SSOT参照 DLID-n3jvsdm4v0j1

P1 で照合すべき委譲先文書一覧。各文書は「規範本体 + 重大度カタログ (拡充済み)」を保持する SoT である。複数文書間の優先順位は「プロジェクト固有 > 内蔵」とする (review_priorities_spec.md)。

| priority | path                                                                                     | doc_type   | 役割                                                                                                                                                                                                                    |
| -------- | ---------------------------------------------------------------------------------------- | ---------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| P1       | [plan_principles_spec.md][plan-principles-spec]                                          | principles | タスク粒度 / 受け入れ基準 / 「やるべき内容」記載原則 / 必読のフィールド / 設計の節の指し方 / タスクグループ / 並列実行可能タスク / 暗黙依存 / トレーサビリティ (規範本体 + 重大度カタログ、A.11/A.12/A.14 取り込み済み) |
| P1       | [additive_development_spec.md][additive-development-spec]                                | principles | 追加開発ワークフロー（旧仕様の置き換え §2、P2 矛盾除外規定の前提）                                                                                                                                                      |
| P1       | `(query-db-rules: "計画書レビューに関するプロジェクト固有の依存関係・ワークフロー規約")` | rules      | プロジェクト固有の依存関係・ワークフロー規約 (規範本体 + 重大度カタログ、query-db-rules で動的解決)                                                                                                                     |
| P1       | 関連設計書・要件定義書 (`.doc_structure.yaml` の doc_type `design` / `requirement`)      | specs      | 計画書が参照する関連設計書・要件定義書 (依存関係ルール、規範本体 + 重大度カタログ)                                                                                                                                      |
| P2       | target plan.json 内部 + 関連設計書・要件定義書との整合性チェック対象                     | specs      | 矛盾検出 (タスク内容と要件・設計の相反記述、P1 で参照した設計書・要件定義書 + target plan.json 間の突合。追加 feature 除外規定は §2 P2 節を参照)                                                                        |
| P3       | [spec_priorities_spec.md][spec-priorities-spec]                                          | principles | 不要な複雑化判定 (§3 主目的にしてはいけないもの / §4 倒錯パターン、Yes/No 判定原則、拡充後はアンチパターン重大度カタログ)                                                                                               |

委譲先ルールが未整備の場合は forge 内蔵ルールへフォールバックする。

## 2. チェック順 DLID-a05t66c2p4ec

種別ごとに「どの委譲先文書から先に読むか」の順序。規範本体は再掲しない:

1. **P1 ルール合致**: [plan_principles_spec.md][plan-principles-spec] → 関連設計書・要件定義書 → `(query-db-rules: "計画書レビューに関するプロジェクト固有の依存関係・ワークフロー規約")` (プロジェクト固有の依存関係・ワークフロー規約) の順で対象 plan.json と照合する (タスク内容の原則 → 要件・設計との対応 → プロジェクト固有 rules。JSON 構造・必須フィールドは計画書生成 script が保証するため対象外)
   - **追加 feature 判定**: [計画書の種別判定][plan-type]に従う。計画書には frontmatter を付与しないため、その欠如を指摘しない
2. **P2 矛盾・齟齬**: P1 で参照した設計書・要件定義書と target plan.json 内部の間で、同一対象への相反記述 (タスク内容と要件・設計の矛盾、タスク間の依存順序矛盾、タスク内部の自己矛盾等) を突き合わせる (不足・欠落は P2 対象外で P1 ルール照合に委ねる)
   - **追加 feature 除外規定**: target が追加 feature の計画書の場合、旧仕様 (既存の計画書・設計書・要件定義書・コード) との相反記述は **差分宣言として意図的なもの** であり P2 矛盾扱いしない ([additive_development_spec.md §2][additive-development-spec-2]「差分開発の要件定義書・設計書はその対象範囲における現在の仕様であり、旧仕様の記述は置き換わっている」)。P2 対象は target 内部のタスク矛盾・依存順序矛盾、または対応する追加 feature の要件定義書・設計書との矛盾に限定する
3. **P3 不要な複雑化**: [spec_priorities_spec.md §3][DLID-2sm20c4wkebx] (主目的にしてはいけないもの) / [spec_priorities_spec.md §4][DLID-5qwy79z8q3p1] (倒錯パターン) を参照し、より少ない要素 (タスク・依存・フェーズ) で同じ目的を達成できる代替案の有無、および倒錯パターン (タスク粒度の過剰分割等) の有無を Yes/No で判定する

## 3. 判定ルール DLID-8yw9833k97tn

| 所見                                                                  | 評価                                                                                                                                                                                                    |
| --------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 規範に違反している                                                    | `valid` とする。修正を責任を持って実行できるか (副作用が限定的か) は `fix_confident` で述べる                                                                                                           |
| 当たる規定がどの規範文書にも無いが、指す問題が対象に実在する          | `invalid` とし、`reason` に、当たる規定が無いことを書く。本体が [review_priorities_spec.md §4][review-priorities-spec-4] の 3 条件を確かめ、すべて満たすものを、ルールの追加を求める Issue の候補にする |
| false positive / グレーゾーン許容範囲内 (principles の許容範囲に該当) | `invalid` とする                                                                                                                                                                                        |
| 対象を読んでも判断が難しく、人間の判断が要る                          | `valid` とし、`confidence` と `fix_confident` を低い側で述べる。本体が提示して採否を得る                                                                                                                |

### ルールの追加を求める Issue の 3 条件 DLID-8ey9p7zpj0m8

| # | 条件               | 内容                                                                                                                    |
| - | ------------------ | ----------------------------------------------------------------------------------------------------------------------- |
| 1 | 該当規定なし       | P1 で参照する SSOT (プロジェクト固有 rules / forge 内蔵 principles / format) のいずれにも該当規定が存在しない           |
| 2 | 再発性または客観性 | 同種の指摘が今回・過去のレビューで複数箇所に観察される (再発性)、または客観的事実で説明可能 (AI 主観の単発判断ではない) |
| 3 | 明文化可能粒度     | ルールとして明文化可能な具体粒度を持ち、Issue として書き起こせる (「主観的にシンプルでない」等の評価語のみは不可)       |

3 条件のいずれかが不成立の場合は、Issue の候補にせず、不成立の条件を報告の理由に記載する。

[review-priorities-spec]: ../review_priorities_spec.md "59c8abf7a87d DLID-dcec6pr177c9"
[review-priorities-spec-4]: ../review_priorities_spec.md#4-ルールの追加を求める-issue-の判定-3-条件-dlid-87csh9eqpyq5 "f1bb77aac1db DLID-87csh9eqpyq5"
[review-priorities-spec-2-2]: ../review_priorities_spec.md#22-severity-の-sot-は委譲先-principles-mandatory-dlid-f90s4ys839cy "f21dcf51e21d DLID-f90s4ys839cy"
[plan-principles-spec]: ../plan_principles_spec.md "3eef41786de3 DLID-t8jcg5jkb5mj"
[plan-type]: ../plan_principles_spec.md#追加-feature-の計画書-dlid-ec9yzsk5466p "058c86b07656 DLID-ec9yzsk5466p"
[additive-development-spec]: ../additive_development_spec.md "edc308b70e79 DLID-cyrk9xr8vcap"
[additive-development-spec-2]: ../additive_development_spec.md#2-実装期間中の旧仕様の置き換え-dlid-rx6fnkscmxnf "7e02540cad74 DLID-rx6fnkscmxnf"
[spec-priorities-spec]: ../spec_priorities_spec.md "e64643c0cec4 DLID-f9ny9e932trv"
[DLID-2sm20c4wkebx]: ../spec_priorities_spec.md#3-主目的にしてはいけないもの-critical-dlid-2sm20c4wkebx "0b30c2a0cfcb DLID-2sm20c4wkebx"
[DLID-5qwy79z8q3p1]: ../spec_priorities_spec.md#4-典型的な倒錯パターン-dlid-5qwy79z8q3p1 "b7d3a8ea6fcd DLID-5qwy79z8q3p1"
