---
doc_link_id: DLID-p1v5z5mme4tw
---

# REQ-026 evaluator の独立評価とメタ観点 要件定義書 DLID-a6y12p85xfsn

## 概要 DLID-h7z4zvbt8y7e

evaluator は、所見を独立に検証し、誤った指摘を退け、本当の原因を示す。利用者は、誤った指摘に振り回されず、根本から効率よく直せる。

[REQ-013 所見評価の独立検証][DLID-hawzjn9swphd] は、所見を返した reviewer とは別の agent（evaluator）による独立評価を課している。しかし現状の evaluator は reviewer と同じ観点文書を同じ向きで読むため、reviewer と同じ誤りを繰り返すことがある。

**本書は evaluator の振る舞いを定める。** 中心は、reviewer とは異なる層（指摘の奥にある本質・対象文書の情報）を見るメタ観点と、それを評価としてどう述べるかである。

**受け渡し・採番・書き出しと終了の値・本体の仕事・データの構造は本書が定めない。** それらは review 機構の共通契約であり、[REQ-029][req-029] が定める。evaluator はその契約に従う。本書は共通契約を繰り返さず、evaluator に固有のことだけを書く。

対象は本体が起動する evaluator（[evaluator.md][evaluator]）である。agenda・consult の表示・記録**機構そのものの再設計**は本書のスコープ外であり、別の差分 feature（agenda 全面刷新）で扱う。再設計が済むまで、consult は agenda へ記録しない。記録を続けると、書き換え途上の agenda に依存して提示が成り立たなくなるためである。

## 対象システムの性質 DLID-gshdfxp6b0fm

開発者が自分の端末で使う review 機構の一部であり、外部公開・本番運用・個人情報の保持を伴わない（[spec_priorities_spec.md §10.1][DLID-r645syjzxag1] の「上記いずれにも該当しない」に該当する）。性能・可用性・運用性の定量目標は持たない。

## 用語 DLID-edczn12sms00

evaluator だけが使う用語を定める。finding・finding_id・evaluation・disposition・結果など、本体も認識する用語は [REQ-029][req-029] が定める。

| 用語     | 定義                                                                                                                                                                                                 |
| -------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| メタ観点 | evaluator が `disposition` を判定する際の手がかり（[evaluator は指摘の奥にある本質・対象情報を疑う][DLID-yx9mk48pma60]）。レビュー観点が対象を照らす規範であるのに対し、メタ観点は判定そのものを疑う |

**`disposition` の値の集合と、各値が何を意味するかは共通契約が定める**（[REQ-029 evaluation の構成][DLID-a2ppgaywcmds]）。本書が定めるのは、evaluator が**どうやってその値を選ぶか**である（[evaluator は指摘の奥にある本質・対象情報を疑う][DLID-yx9mk48pma60]）。

## 要件一覧 DLID-f2pg54enw9nt

evaluator の仕事は、対象のすべてを読んで所見の当否を判定し、評価を返すことである。入力の得方と評価の渡し方は共通契約が定めるため、本書は**何を手がかりに判定し、何を述べるか**を定める。

### 0. evaluator の定義が持つもの DLID-dtpfs3mwd46p

#### evaluator の定義が持つ中身 DLID-047nk4rzb4gn

agent の定義が何を持つかという形は共通契約が定める（[REQ-029 扱いと呼び方はそれぞれの定義が持つ][DLID-h9m7w3pfay3q]）。本節は、そのうち evaluator に固有の中身を定める。

| 持つもの                                    | 中身                                                                                                                    |
| ------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------- |
| script の呼び方                             | 入力のパスを得る script・評価を渡す script を、どう呼ぶか                                                               |
| 入力の各項目の扱い                          | 依頼の項目が何であり、どう扱うか。**所見をどう読むか**                                                                  |
| 対象の読み方                                | **所見の有無によらず、対象のすべてを全文読む**。そのうえで所見を判定する                                                |
| target 種別の判定基準と、種別ごとに読む文書 | reviewer と同じもの。共通の規範は定義が持つ写し、種別ごとの文書は script の一覧のとおりに、所見の有無によらずすべて読む |
| メタ観点                                    | [evaluator は指摘の奥にある本質・対象情報を疑う][DLID-yx9mk48pma60] の 5 つ                                             |
| 評価として何を述べるか                      | `disposition` をどう判定するか、`reason` に何を書くか                                                                   |

**対象は、所見の有無によらず、すべて全文読む。** 読む範囲を所見が決めない。所見は判定の対象であり、読む範囲の手がかりではない。対象を読まなければ、所見の見落としも誤読も判定できず、[evaluator は reviewer の見落としを新規に指摘できる][DLID-ydyn01vdpd85] の新規指摘も生じない。reviewer と同じ対象を読み直すことは重複ではなく、独立した検証のために必要なことである。reviewer と異なるのは、読んだ結果で何を作るか（reviewer は所見を作り、evaluator は所見の当否を判定して見落としを新規に指摘する）である（[evaluator が評価として返すもの][DLID-4cwy5kqnhnv0]）。

**target 種別の判定と、種別ごとに読む文書は reviewer と同じものを用いる。** evaluator は読む対象のファイルごとに種別を判定し、その種別に対応する観点文書を読む。判定の基準は [REQ-027 の種別判定][DLID-e5f36xyzh6me]、文書の対応は [REQ-027 の種別ごとの文書][DLID-61hb0xx1e7p1] が定める。

### 1. 作業 DLID-400vabqahndv

#### evaluator は指摘の奥にある本質・対象情報を疑う DLID-yx9mk48pma60

evaluator は `disposition` を判定する際、次の 5 つを**メタ観点**として考える。網羅を課すものではなく、態度として持つ。

- 指摘された問題は本当にそれが原因か。個々の指摘の奥に、もっと本質的な原因は無いか。複数の指摘が実は 1 つの原因から出ていないか
- 修正の元になった開発文書・ソースコードの情報自体が誤っていないか
- 既存の決定（ADR 等）は、外から正しい・間違っていると判定しない。判定できるのは形式・論理的整合性・書き換え禁止のような手続きの違反までである
- 所見や規範文書は、まず最も合理的な読み方（目的に照らした読み方）を試し、それでも成立しないときだけ欠陥を疑う
- この所見・この判定が間違っているとしたら、どこがどう間違っているか

**本質・原因が無いこともある。作り出さないこと**——成立しない共通原因を書いてはならない。無いと判断したなら、その判断と根拠を `reason` に述べる。強制的に「無いことを明示する 1 項目」を作る必要はない——書きたいことがあれば書き、無ければ書かない。

規範文書自体の欠陥（`flawed_premise`）は、上記を尽くしてもなお成立しないときの結果であり、独立して優先的に探すものではない。

evaluator は自身の判断を見た目だけ整えるために、成立しないと分かっている根拠を作り出してはならない。

#### evaluator は reviewer の見落としを新規に指摘できる DLID-ydyn01vdpd85

evaluator は、reviewer が返した finding のどれとも対応しない問題を発見した場合、その問題に finding_id を採番して、それを参照する evaluation として新規に指摘してよい。

- **採番は script が行う。** 新規指摘の ID がどこから始まり、その出自がどう分かるかは共通契約が定める（[REQ-029 finding_id は script が採番する][DLID-q8epb0ynrd23]）
- 参照先の finding が存在しないため、`location` を自ら明示する（同 [REQ-029 evaluation の構成][DLID-a2ppgaywcmds]）
- 新規指摘の `disposition` は `valid` とする。evaluator が自ら成立すると判断して挙げた指摘であり、退ける判定（`invalid` 等）は当たらない

### 2. 出力 DLID-jbp0nefgh62m

#### evaluator が評価として返すもの DLID-4cwy5kqnhnv0

evaluator は判定した評価を渡す。渡し方・書き出す時機・終了の値は共通契約が定める（[REQ-029 入力は `review_id` と `round_number` で受け渡す][DLID-tgyfygv11b5m]・[REQ-029 書き出しは判断を確定させた後に行う][DLID-x4jjtafe7tcd]・[REQ-029 終了の値で結果の成否を表す][DLID-54wxyg89kwrs]）。本節は evaluator が何を返すかを定める。

**確定後に書き出す規則は evaluator でとくに重要である。** 複数の所見を 1 件の評価で束ねる（[evaluator は指摘の奥にある本質・対象情報を疑う][DLID-yx9mk48pma60]）には全所見を見てから評価を確定する必要があり、判断しながら逐次書き出すと束ねる評価が書けない。

- **所見が 0 件でも、評価が 0 件とは限らない。** 所見が指していない問題は、所見の有無にかかわらず新規に指摘できる（[evaluator は reviewer の見落としを新規に指摘できる][DLID-ydyn01vdpd85]）
- **所見の有無によらず、依頼の `targets` が指す対象のすべてと、種別ごとに読む文書を自分で読んでから、評価を決める。** 読む対象を絞らず、読まずに評価を決めてはならない。所見が 0 件のときの evaluator の独立した検証は、対象を読んで新規に指摘するものが無いと確かめることだからである
- 所見も新規に指摘するものも無ければ、評価は 0 件とする。この場合も終了の値を渡す
- 評価が 0 件で終了の値が `"0"` であることが「評価すべき所見も、新規に指摘するものも無かった」を表す

#### evaluator はエラー値を持たない DLID-rsk8xcyqgs2d

終了の値で成否を表す仕組みは共通契約が定める（[REQ-029 終了の値で結果の成否を表す][DLID-54wxyg89kwrs]）。**evaluator が挙げうるエラー値は 1 つも無い。** 正常終了の `"0"` だけを渡す。

evaluator が出会うエラーは、いずれも、エラー値を与える条件（[error_classification_spec.md §5][DLID-nz2dafpnaf34]）を満たさない。

| エラーに見えるもの                  | なぜエラー値にしないか                                                                                                                                                                  |
| ----------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 所見が指す箇所が読めない            | **判定材料であり、エラーではない。** 指摘が成立しないことを意味するため、`invalid` または `misunderstanding` として評価できる（[error_classification_spec.md §2.1][DLID-1evp4g4x9qr1]） |
| 依頼・所見へ到達できない            | script が感知して失敗し、evaluator は始まらない（[evaluator の入力][DLID-bgse98q4gaj3]）                                                                                                |
| target 種別に対応する文書が読めない | 原因が配置の破損（バグ）か実行環境の障害であり、原因ごとの値は作らない（[error_classification_spec.md §4][DLID-y2v68yz00rhw]）                                                          |

**失敗しないという意味ではない。** 書けない異常終了（落ちた・黙って終えた・起動に失敗した）は起こりうる。それは終了の値が取れないことで表され、値を定義して申告するものではない（[REQ-029 終了の値で結果の成否を表す][DLID-54wxyg89kwrs]）。

### データモデル DLID-p4cd48fr9qby

#### evaluator の入力 DLID-bgse98q4gaj3

evaluator は依頼と、reviewer が返した所見を読む。専用の入力ファイルを持たない。

| 読むもの | 構成                                                             |
| -------- | ---------------------------------------------------------------- |
| 依頼     | 共通契約が定める（[REQ-029 依頼の構成][DLID-vkhhnwm47d31]）      |
| 所見     | 同 [REQ-029 finding の構成][DLID-ef3qz6ph0ewg]。0 件のこともある |

**2 つを 1 つに束ねた入力ファイルを作らない。** 写しを作れば、原本と同じ内容が 2 箇所に置かれる。依頼は公開後に書き換えられず、結果は上書きされないため、別々に読んでも組がずれない。

**レビューが正常に終わっていなければ、所見へ到達できない。** そこで止まり、評価に入れない（同 [REQ-029 終了の値で結果の成否を表す][DLID-54wxyg89kwrs]）。

## 未確定事項 DLID-wm4hb98xb73k

| ID      | 内容                                                                                                                                                             | 期限   |
| ------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------ |
| TBD-001 | メタ観点 5 項目（[evaluator は指摘の奥にある本質・対象情報を疑う][DLID-yx9mk48pma60]）のうち、evaluator が実際に実行できるかは未検証。実効性の検証は実装後に行う | 実装後 |

[req-029]: REQ-029_review_exchange.md "1b2838675bd4 DLID-5vrs9fnet7de"
[evaluator]: ../../../../plugins/forge/agents/evaluator.md
[DLID-e5f36xyzh6me]: REQ-027_reviewer.md#対象ごとに-target-種別を判定する-dlid-e5f36xyzh6me "116ad1a768fc DLID-e5f36xyzh6me"
[DLID-61hb0xx1e7p1]: REQ-027_reviewer.md#target-種別ごとに扱う文書-dlid-61hb0xx1e7p1 "89ba275c2f3e DLID-61hb0xx1e7p1"
[DLID-yx9mk48pma60]: #evaluator-は指摘の奥にある本質対象情報を疑う-dlid-yx9mk48pma60 "e172fac542e0 DLID-yx9mk48pma60"
[DLID-a2ppgaywcmds]: REQ-029_review_exchange.md#evaluation-の構成-dlid-a2ppgaywcmds "79d8a30a6df3 DLID-a2ppgaywcmds"
[DLID-h9m7w3pfay3q]: REQ-029_review_exchange.md#扱いと呼び方はそれぞれの定義が持つ-dlid-h9m7w3pfay3q "7897672ea098 DLID-h9m7w3pfay3q"
[DLID-4cwy5kqnhnv0]: #evaluator-が評価として返すもの-dlid-4cwy5kqnhnv0 "b4e42c1de92d DLID-4cwy5kqnhnv0"
[DLID-ydyn01vdpd85]: #evaluator-は-reviewer-の見落としを新規に指摘できる-dlid-ydyn01vdpd85 "83a6a5cd6ff4 DLID-ydyn01vdpd85"
[DLID-q8epb0ynrd23]: REQ-029_review_exchange.md#finding_id-は-script-が採番する-dlid-q8epb0ynrd23 "9ee40ec5129d DLID-q8epb0ynrd23"
[DLID-54wxyg89kwrs]: REQ-029_review_exchange.md#終了の値で結果の成否を表す-mandatory-dlid-54wxyg89kwrs "183ba98a0e54 DLID-54wxyg89kwrs"
[DLID-x4jjtafe7tcd]: REQ-029_review_exchange.md#書き出しは判断を確定させた後に行う-dlid-x4jjtafe7tcd "f05e9d1939ac DLID-x4jjtafe7tcd"
[DLID-tgyfygv11b5m]: REQ-029_review_exchange.md#入力は-review_id-と-round_number-で受け渡す-mandatory-dlid-tgyfygv11b5m "cb355e84630c DLID-tgyfygv11b5m"
[DLID-bgse98q4gaj3]: #evaluator-の入力-dlid-bgse98q4gaj3 "44da19a632a2 DLID-bgse98q4gaj3"
[DLID-vkhhnwm47d31]: REQ-029_review_exchange.md#依頼の構成-dlid-vkhhnwm47d31 "c6294e832bca DLID-vkhhnwm47d31"
[DLID-ef3qz6ph0ewg]: REQ-029_review_exchange.md#finding-の構成-dlid-ef3qz6ph0ewg "6dbbab21a487 DLID-ef3qz6ph0ewg"
[DLID-hawzjn9swphd]: ../../forge/requirements/REQ-013_review_policy.md#所見評価の独立検証と全所見が評価に紐づくことの機械的な保証-dlid-hawzjn9swphd "01a8727e82b0 DLID-hawzjn9swphd"
[DLID-r645syjzxag1]: ../../../../plugins/forge/docs/spec_priorities_spec.md#101-重大度スコープ-dlid-r645syjzxag1 "abd7aa1e581b DLID-r645syjzxag1"
[DLID-nz2dafpnaf34]: ../../../../plugins/forge/docs/error_classification_spec.md#5-値を足すときの問い-dlid-nz2dafpnaf34 "d0604ce767aa DLID-nz2dafpnaf34"
[DLID-1evp4g4x9qr1]: ../../../../plugins/forge/docs/error_classification_spec.md#21-エラーではないもの-判定できるもの-dlid-1evp4g4x9qr1 "c5e8f59f025d DLID-1evp4g4x9qr1"
[DLID-y2v68yz00rhw]: ../../../../plugins/forge/docs/error_classification_spec.md#4-原因-dlid-y2v68yz00rhw "1107e9dc2a17 DLID-y2v68yz00rhw"
