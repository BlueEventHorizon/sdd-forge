---
doc_link_id: DLID-spgw9f5y6thy
---

# code レビュー基準 DLID-txgrjrgwkxrs

> SoT: [review_priorities_spec.md][review-priorities-spec]
> 重大度判定 / グレーゾーン許容範囲は委譲先 principles 側を参照すること。本ファイルは判断を持たない。
> severity は委譲先 principles の重大度カタログから取得する ([review_priorities_spec.md §2.2][review-priorities-spec-2-2])。

## 1. SSOT参照 DLID-4deh3fzhm9x1

P1 で照合すべき委譲先文書一覧。各文書は「規範本体 + 重大度カタログ (拡充済み)」を保持する SoT である。複数文書間の優先順位は「プロジェクト固有 > 内蔵」とする (review_priorities_spec.md)。

| priority | path                                                                                                   | doc_type   | 役割                                                                                                              |
| -------- | ------------------------------------------------------------------------------------------------------ | ---------- | ----------------------------------------------------------------------------------------------------------------- |
| P1       | `(query-db-rules: "コードレビューに関するプロジェクト固有の実装・コーディング・出力フォーマット規約")` | rules      | プロジェクト固有の実装・コーディング・出力フォーマット規約 (規範本体 + 重大度カタログ、query-db-rules で動的解決) |
| P1       | 関連設計書 (`.doc_structure.yaml` の doc_type `design`)                                                | specs      | target に対応する関連設計書 (規範本体 + 重大度カタログ)                                                           |
| P1       | [deterministic_generation_spec.md][deterministic-generation-spec]                                      | principles | 決定論的な生成物の作り手 (AI が組み立てる生成物・検査の置き場・適用しない場面、規範本体 + §8 重大度カタログ)      |
| P2       | 関連設計書と実装の整合性チェック対象                                                                   | specs      | 矛盾検出 (P1 で参照した設計書 + target_files 間の相反記述を突合)                                                  |
| P3       | [forge_anti_patterns.md][forge-anti-patterns]                                                          | principles | 不要な複雑化判定 (Yes/No 判定原則、拡充後はアンチパターン重大度カタログ)                                          |

委譲先ルールが未整備の場合は forge 内蔵ルールへフォールバックする。

## 2. チェック順 DLID-5jxvea20ckbt

種別ごとに「どの委譲先文書から先に読むか」の順序。規範本体は再掲しない:

1. **P1 ルール合致**: `(query-db-rules: "コードレビューに関するプロジェクト固有の実装・コーディング・出力フォーマット規約")` → 関連設計書の順で対象コードと照合する
2. **P2 矛盾・齟齬**: P1 で参照した設計書と target_files 間で、同一対象への相反記述 (インターフェース定義 / データモデル / 処理フロー等) を突き合わせる (不足・欠落は P2 対象外)
3. **P3 不要な複雑化**: [forge_anti_patterns.md][forge-anti-patterns] を参照し、より少ない要素で同じ目的を達成できる代替案の有無を Yes/No で判定する

## 3. 判定ルール DLID-xye42s3bmpb8

| 所見                                                                  | 評価                                                                                                                                                                                                    |
| --------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 規範に違反している                                                    | `valid` とする。修正を責任を持って実行できるか (副作用が限定的か) は `fix_confident` で述べる                                                                                                           |
| 当たる規定がどの規範文書にも無いが、指す問題が対象に実在する          | `invalid` とし、`reason` に、当たる規定が無いことを書く。本体が [review_priorities_spec.md §4][review-priorities-spec-4] の 3 条件を確かめ、すべて満たすものを、ルールの追加を求める Issue の候補にする |
| false positive / グレーゾーン許容範囲内 (principles の許容範囲に該当) | `invalid` とする                                                                                                                                                                                        |
| 対象を読んでも判断が難しく、人間の判断が要る                          | `valid` とし、`confidence` と `fix_confident` を低い側で述べる。本体が提示して採否を得る                                                                                                                |

### ルールの追加を求める Issue の 3 条件 DLID-bekxrdnrhpqz

| # | 条件               | 内容                                                                                                                    |
| - | ------------------ | ----------------------------------------------------------------------------------------------------------------------- |
| 1 | 該当規定なし       | P1 で参照する SSOT (プロジェクト固有 rules / forge 内蔵 principles / format) のいずれにも該当規定が存在しない           |
| 2 | 再発性または客観性 | 同種の指摘が今回・過去のレビューで複数箇所に観察される (再発性)、または客観的事実で説明可能 (AI 主観の単発判断ではない) |
| 3 | 明文化可能粒度     | ルールとして明文化可能な具体粒度を持ち、Issue として書き起こせる (「主観的にシンプルでない」等の評価語のみは不可)       |

3 条件のいずれかが不成立の場合は、Issue の候補にせず、不成立の条件を報告の理由に記載する。

[review-priorities-spec]: ../review_priorities_spec.md "59c8abf7a87d DLID-dcec6pr177c9"
[review-priorities-spec-4]: ../review_priorities_spec.md#4-ルールの追加を求める-issue-の判定-3-条件-dlid-87csh9eqpyq5 "f1bb77aac1db DLID-87csh9eqpyq5"
[review-priorities-spec-2-2]: ../review_priorities_spec.md#22-severity-の-sot-は委譲先-principles-mandatory-dlid-f90s4ys839cy "f21dcf51e21d DLID-f90s4ys839cy"
[deterministic-generation-spec]: ../deterministic_generation_spec.md "75383cc8c6d8 DLID-tm2m7nv23dqd"
[forge-anti-patterns]: ../forge_anti_patterns.md "0e4a099e332f DLID-wkh7nt1wrds7"
