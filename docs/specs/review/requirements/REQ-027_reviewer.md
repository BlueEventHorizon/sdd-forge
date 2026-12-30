---
doc_link_id: DLID-y42g1frxwkf5
---

# REQ-027 reviewer の入力・作業・出力の契約 要件定義書 DLID-xyv3gbcyfz3e

## 概要 DLID-c1d7z47szkfc

reviewer は、対象に合った規範で読み、誤りを見落とさずに挙げる。利用者は、気づけなかった誤りを根拠とともに知ることができる。

本書には、通常は設計書に属する具体的な記述（script のパス・文書名・エラー値等）を含む。これは、既に決定済みで選択の余地が無い事項を要件定義書に具体的に書く原則（[spec_design_boundary_spec.md §2][DLID-a6s8swg9v5g4]）に基づく。

**本書は reviewer の振る舞いを定める。** 対象をどう読み、target 種別をどう判定し、種別ごとに何を読み、何を所見として挙げるかである。

**機密情報の混入確認は本書の対象外である。** レビューとは別の検査工程として分離する。

**受け渡し・採番・書き出しと終了の値・本体の仕事・データの構造は本書が定めない。** それらは review 機構の共通契約であり、[REQ-029][req-029] が定める。reviewer はその契約に従う。本書は共通契約を繰り返さず、reviewer に固有のことだけを書く。

対象は本体が起動する reviewer（[reviewer.md][reviewer]）である。

## 対象システムの性質 DLID-zqty73pb6rzv

開発者が自分の端末で使う review 機構の一部であり、外部公開・本番運用・個人情報の保持を伴わない（[spec_priorities_spec.md §10.1][DLID-r645syjzxag1] の「上記いずれにも該当しない」に該当する）。性能・可用性・運用性の定量目標は持たない。

## 用語 DLID-zrv1z7gs5bbv

reviewer だけが使う用語を定める。レビュー・ラウンド・依頼・finding・結果など、本体も認識する用語は [REQ-029][req-029] が定める。

| 用語         | 定義                                                                                                                                                     |
| ------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------- |
| target 種別  | 依頼が指す対象ごとに reviewer が判定する区分。code / requirement / design / plan / uxui の 5 つ（[対象ごとに target 種別を判定する][DLID-e5f36xyzh6me]） |
| レビュー観点 | 対象を照らして違反を検出するための規範の集まり。本文では単に「観点」と記すことがある                                                                     |
| 観点文書     | レビュー観点を載せた文書（`criteria/review_criteria_*.md`）。規範そのものは持たず、規範文書へ委譲する（[target 種別ごとに扱う文書][DLID-61hb0xx1e7p1]）  |

## 要件一覧 DLID-ecm5f8yjvq4k

reviewer の仕事は、依頼を得て対象を読み、レビュー観点を適用して所見を返すことである。依頼の受け取り方と所見の渡し方は共通契約が定めるため、本書は**対象をどう読み、何を挙げるか**を定める。

### 0. reviewer の定義が持つもの DLID-nvca6537fs6z

#### reviewer の定義が持つ中身 DLID-2qvrx06zm1vg

agent の定義が何を持つかという形は共通契約が定める（[REQ-029 扱いと呼び方はそれぞれの定義が持つ][DLID-h9m7w3pfay3q]）。本節は、そのうち reviewer に固有の中身を定める。

| 持つもの                                           | 中身                                                                                                  |
| -------------------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| script の呼び方                                    | 依頼のパスを得る script・所見を渡す script を、どう呼ぶか                                             |
| 依頼の各項目の扱い                                 | 項目が何であり、どう扱うか。値を持たないときにどう扱うか                                              |
| 対象の読み方                                       | 持ち分のファイルをどう読むか（[対象を読む][DLID-v2m03ahq2mbc]）                                       |
| target 種別の判定基準と、target 種別ごとに読む文書 | [対象ごとに target 種別を判定する][DLID-e5f36xyzh6me]・[target 種別ごとに扱う文書][DLID-61hb0xx1e7p1] |
| 所見として何を述べるか                             | 何を問題として挙げ、どこまで書くか                                                                    |

### 1. 作業 DLID-9r4c9bh8hx4d

本節が定めるのは、本書が変える部分である。ここに無い事柄は現行のまま有効である。

#### 対象を読む DLID-v2m03ahq2mbc

reviewer は、依頼の `targets` が持つ `paths`（持ち分のファイル）を全文読む。形の定義は共通契約が持つ（[REQ-029 依頼の構成][DLID-vkhhnwm47d31]）。

reviewer は対象を確定しない。ディレクトリの展開も、差分からの確定もしない。本体が対象を列挙して持ち分に分け、依頼に載せる（[REQ-029 対象のファイルを持ち分にまとめ、持ち分と関連文書の単位を作る][dl-n8abzy]・[REQ-029 全対象がどこかの単位の持ち分になることを、script が検証する][dl-rsrve1]）。

#### 対象ごとに target 種別を判定する DLID-e5f36xyzh6me

reviewer は対象ごとに target 種別を判定する。依頼は種別を運ばない（[REQ-029 依頼は対象の種別を載せない][DLID-yf6ggq88393d]）。

判定する target 種別は **code / requirement / design / plan / uxui** の 5 つとする。ADR は design として扱う。

判定の材料は 2 つあり、**先に設定を引いて種別を決め、決まらないものと細分が要るものだけファイルを読む**。

| 材料                         | 何が決まるか                                                                                                                                                                                 | 取得の仕方                                                                                                                                                                                                                                                                                                                                                              |
| ---------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `.doc_structure.yaml` の宣言 | 文書が requirement / design / plan のどれか。プロジェクトが specs のパスと種別の対応を宣言している                                                                                           | **script が解決する。** `plugins/forge/scripts/doc_structure/resolve_doc_structure.py` を改修し、パスを与えて種別を返す口を設ける（新設しない。同 script が既に `.doc_structure.yaml` の解決を担っており、別 script にすると同じ設定を解釈する箇所が 2 つになる）。reviewer へは、対象の全件を 1 回で受け取り、種別と読む文書の一覧を返す script が、この口を使って渡す |
| ファイルそのもの             | 設定で決まらないものは、ソースコードか否か。requirement / design と分かった文書は、UI を扱う文書（デザイントークン・UI コンポーネント・画面・UX 評価、設計書の UI 設計）であれば uxui とする | reviewer が読む                                                                                                                                                                                                                                                                                                                                                         |

**設定にも実体にも当たらずに、名前だけで target 種別を当ててはならない。** 設定が宣言している対応を使うことは、これに当たらない。

**どちらの材料でも決まらない対象は、[target 種別ごとに扱う文書][DLID-61hb0xx1e7p1] の「全 target 種別に共通」の文書だけで見る。** 推測で 1 つに寄せない。target 種別は、共通の文書に上乗せする文書を選ぶためのものであり、決まらないことは所見にもエラーにもならない。

`.doc_structure.yaml` を AI が読まない。設定ファイルの解釈は決定論であり script の仕事である（[deterministic_generation_spec.md §6][DLID-pehqhke91kkt]）。

#### target 種別ごとに扱う文書 DLID-61hb0xx1e7p1

target 種別ごとに、reviewer が扱うものを次のとおり定める。内蔵文書は固定の位置にある。「全 target 種別に共通」の文書は、reviewer の定義が原本から機械生成した写しを持ち、reviewer は起動時の文脈から得る（読み飛ばせない）。種別ごとの文書は、script が返す一覧のとおりに reviewer が読む。プロジェクト固有の文書は依頼の `reference_ids` が DLID で運び、reviewer は読む時点で位置を得る（[REQ-029 依頼の構成][DLID-vkhhnwm47d31]）。

**「全 target 種別に共通」の文書はすべての対象に適用する。target 種別が決まった対象には、その種別の文書を上乗せする。**

**全 target 種別に共通**

| 文書                                  | 役割                                         |
| ------------------------------------- | -------------------------------------------- |
| `criteria/review_criteria_generic.md` | すべての対象に適用するレビュー観点           |
| `review_priorities_spec.md`           | 重大度の判断基準                             |
| `scope_proportionality_spec.md`       | 比例性の原則（過剰設計の抑止）               |
| `error_classification_spec.md`        | エラーの定義・分類（回復可能性）・原因の扱い |

**code（ソースコード）**

| 区分             | 内容                                                                                          |
| ---------------- | --------------------------------------------------------------------------------------------- |
| レビュー観点     | `criteria/review_criteria_code.md`                                                            |
| 内蔵規範         | `deterministic_generation_spec.md` / `forge_anti_patterns.md` / `strategy_principles_spec.md` |
| プロジェクト固有 | 実装・コーディング・出力フォーマット規約                                                      |
| 突き合わせ対象   | 対象に対応する関連設計書                                                                      |

**requirement（要件定義書）**

| 区分             | 内容                                                                                                                                                                                                           |
| ---------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| レビュー観点     | `criteria/review_criteria_requirement.md`                                                                                                                                                                      |
| 内蔵規範         | `requirement_principles_spec.md` / `requirement_format.md` / `spec_design_boundary_spec.md` / `spec_priorities_spec.md` / `additive_development_spec.md` / `frontmatter_format.md` / `document_style_guide.md` |
| プロジェクト固有 | 文書記述・仕様記述規約                                                                                                                                                                                         |
| 突き合わせ対象   | 対象ファイル内部 / 関連設計書                                                                                                                                                                                  |

**design（設計書・ADR）**

| 区分             | 内容                                                                                                                                                                                                                                                                                   |
| ---------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| レビュー観点     | `criteria/review_criteria_design.md`                                                                                                                                                                                                                                                   |
| 内蔵規範         | `spec_design_boundary_spec.md` / `design_principles_spec.md` / `design_method.md` / `additive_development_spec.md` / `frontmatter_format.md` / `adr_format.md` / `adr_principles_spec.md` / `document_style_guide.md` / `deterministic_generation_spec.md` / `spec_priorities_spec.md` |
| プロジェクト固有 | アーキテクチャ・設計規約                                                                                                                                                                                                                                                               |
| 突き合わせ対象   | 対象ファイル内部 / 関連要件定義書                                                                                                                                                                                                                                                      |

**plan（計画書）**

| 区分             | 内容                                                                                                                                             |
| ---------------- | ------------------------------------------------------------------------------------------------------------------------------------------------ |
| レビュー観点     | `criteria/review_criteria_plan.md`                                                                                                               |
| 内蔵規範         | `plan_principles_spec.md` / `additive_development_spec.md` / `frontmatter_format.md` / `spec_priorities_spec.md` / `strategy_principles_spec.md` |
| プロジェクト固有 | 依存関係・ワークフロー規約                                                                                                                       |
| 突き合わせ対象   | 対象の計画書内部 / 関連設計書・要件定義書                                                                                                        |

**uxui（UI / UX に関わる文書）**

| 区分             | 内容                                                  |
| ---------------- | ----------------------------------------------------- |
| レビュー観点     | `criteria/review_criteria_uxui.md`                    |
| 内蔵規範         | `document_style_guide.md` / `spec_priorities_spec.md` |
| プロジェクト固有 | デザインシステム・HIG 準拠規約                        |
| 突き合わせ対象   | 対象ファイル内部 / 関連要件定義書・設計書             |

- 観点文書から規範への委譲は観点文書の側が持つ。ここで定めるのは**何を読み、何と突き合わせるか**であり、規範の中身を本書に再掲しない（定義が持つ写しは原本から機械生成し、原本と一致することを lint が検査する）
- 「プロジェクト固有」の欄は、依頼が運ぶ文書のうちその target 種別で用いるものを示す
- この対応が変わるときは、対応する観点文書・規範文書の変更と同じ機会に本書も直す

### 2. 出力 DLID-dsq473b4eaxa

#### reviewer が所見として返すもの DLID-15zpka7ar2n2

reviewer は対象を読んで得た所見を渡す。渡し方・書き出す時機・終了の値は共通契約が定める（[REQ-029 入力は `review_id` と `round_number` で受け渡す][DLID-tgyfygv11b5m]・[REQ-029 書き出しは判断を確定させた後に行う][DLID-x4jjtafe7tcd]・[REQ-029 終了の値で結果の成否を表す][DLID-54wxyg89kwrs]）。本節は reviewer が何を返すかを定める。

- **所見が無い場合は 1 件も渡さない。** 「指摘なし」を表すのは、所見 0 件で正常に終えたことである
- **reviewer は交換可能であり、どの reviewer であってもこの契約を分岐させない**

#### reviewer が挙げるエラー値 DLID-38bnbha783nq

終了の値で成否を表す仕組みは共通契約が定める（[REQ-029 終了の値で結果の成否を表す][DLID-54wxyg89kwrs]）。**reviewer が挙げうるエラー値は次の 1 つだけである。**

| エラー値            | 意味                                   | 由来                            |
| ------------------- | -------------------------------------- | ------------------------------- |
| `target_unreadable` | 対象が読めない（存在しない・読めない） | [対象を読む][DLID-v2m03ahq2mbc] |

**これにエラー値を与えるのは、受け取る側の振る舞いが変わるからである。** レビュー対象は利用者が指定する（[対象を読む][DLID-v2m03ahq2mbc]）。存在しないパスを指定することは、原因が利用者の入力であり、受け取った側は指定の誤りとして利用者へ伝えられる。

**文書が読めないことには、エラー値を与えない。** [target 種別ごとに扱う文書][DLID-61hb0xx1e7p1] が定める文書は、内蔵規範なら配布物の固定の位置にあり、プロジェクト固有のものは本体が依頼を組み立てる時点で実在するパスを渡す。読めないのは、原因が配置の破損（バグ）か実行環境の障害であり、原因ごとの値や回復経路は作らない（[error_classification_spec.md §4][DLID-y2v68yz00rhw]）。止まることに変わりはないが、値で区別しないエラーとして現れれば足りる。

**target 種別が判定できないことはエラーに含めない。** その対象は [target 種別ごとに扱う文書][DLID-61hb0xx1e7p1] の「全 target 種別に共通」の文書だけで見る（[対象ごとに target 種別を判定する][DLID-e5f36xyzh6me]）ため、正常終了の範囲である。

[req-029]: REQ-029_review_exchange.md "1b2838675bd4 DLID-5vrs9fnet7de"
[reviewer]: ../../../../plugins/forge/agents/reviewer.md
[DLID-e5f36xyzh6me]: #対象ごとに-target-種別を判定する-dlid-e5f36xyzh6me "116ad1a768fc DLID-e5f36xyzh6me"
[DLID-61hb0xx1e7p1]: #target-種別ごとに扱う文書-dlid-61hb0xx1e7p1 "89ba275c2f3e DLID-61hb0xx1e7p1"
[DLID-h9m7w3pfay3q]: REQ-029_review_exchange.md#扱いと呼び方はそれぞれの定義が持つ-dlid-h9m7w3pfay3q "7897672ea098 DLID-h9m7w3pfay3q"
[DLID-v2m03ahq2mbc]: #対象を読む-dlid-v2m03ahq2mbc "2a48eac3a4bc DLID-v2m03ahq2mbc"
[DLID-vkhhnwm47d31]: REQ-029_review_exchange.md#依頼の構成-dlid-vkhhnwm47d31 "c6294e832bca DLID-vkhhnwm47d31"
[dl-rsrve1]: REQ-029_review_exchange.md#全対象がどこかの単位の持ち分になることをscript-が検証する-dl-rsrve1 "b318a5dbd288 dl-rsrve1"
[dl-n8abzy]: REQ-029_review_exchange.md#対象のファイルを持ち分にまとめ持ち分と関連文書の単位を作る-dl-n8abzy "165018eb676e dl-n8abzy"
[DLID-yf6ggq88393d]: REQ-029_review_exchange.md#依頼は対象の種別を載せない-dlid-yf6ggq88393d "314dac6a1094 DLID-yf6ggq88393d"
[DLID-54wxyg89kwrs]: REQ-029_review_exchange.md#終了の値で結果の成否を表す-mandatory-dlid-54wxyg89kwrs "183ba98a0e54 DLID-54wxyg89kwrs"
[DLID-x4jjtafe7tcd]: REQ-029_review_exchange.md#書き出しは判断を確定させた後に行う-dlid-x4jjtafe7tcd "f05e9d1939ac DLID-x4jjtafe7tcd"
[DLID-tgyfygv11b5m]: REQ-029_review_exchange.md#入力は-review_id-と-round_number-で受け渡す-mandatory-dlid-tgyfygv11b5m "cb355e84630c DLID-tgyfygv11b5m"
[DLID-a6s8swg9v5g4]: ../../../../plugins/forge/docs/spec_design_boundary_spec.md#2-判断基準-dlid-a6s8swg9v5g4 "a6fd9b590f2f DLID-a6s8swg9v5g4"
[DLID-r645syjzxag1]: ../../../../plugins/forge/docs/spec_priorities_spec.md#101-重大度スコープ-dlid-r645syjzxag1 "abd7aa1e581b DLID-r645syjzxag1"
[DLID-pehqhke91kkt]: ../../../../plugins/forge/docs/deterministic_generation_spec.md#6-適用しない場面-dlid-pehqhke91kkt "b5cb161bc051 DLID-pehqhke91kkt"
[DLID-y2v68yz00rhw]: ../../../../plugins/forge/docs/error_classification_spec.md#4-原因-dlid-y2v68yz00rhw "1107e9dc2a17 DLID-y2v68yz00rhw"
