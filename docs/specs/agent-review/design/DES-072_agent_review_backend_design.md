---
doc_link_id: DLID-rzp2zxe38068
---

# DES-072 agent-review バックエンド設計 DLID-rzvsae6xtwn4

## 1. 概要 DLID-wma6qrxsg898

`agent-review` は、read-only カスタム Agent `reviewer` を実行主体とするレビューバックエンド SKILL である。SKILL が担うのは**可用性検査だけ**であり、reviewer の起動と所見の受け渡しは `/forge:review` 本体が直接行う（[DES-084][des-084]・[REQ-029][req-029]）。

バックエンドは Agent セッション、レビュー履歴、DB レコード、解放すべき資源を保持しない。

## 2. アーキテクチャ DLID-t6ybwc54kjbd

この構成は、次の要件を全体の構成で受ける（他の節は受けない）。

- 本体が reviewer をラウンドごとに新しく起動する（下図の本体から reviewer への辺。DLID-mh9ffqf4s4fx）
- 構成要素は SKILL・カスタム Agent・プラグイン内の script と文書だけで、外部のツールや常駐の資源を持たない（DLID-79xpgntmyf5k）

```mermaid
flowchart LR
    Body["/forge:review 本体"]
    Backend["agent-review SKILL"]
    Agent["reviewer<br/>custom Agent"]
    Parts["reviewer が呼ぶ script・文書"]

    Body -->|"可用性検査"| Backend
    Backend -->|"定義を読む（起動しない）"| Agent
    Backend -->|"存在を確かめる"| Parts
    Body -->|"review_id / round_number（ラウンドごとに新規起動）"| Agent
```

### 2.1 コンポーネント DLID-x7dezwckz2wf

| コンポーネント       | 責務                                                                                                   |
| -------------------- | ------------------------------------------------------------------------------------------------------ |
| `agent-review` SKILL | 可用性検査（reviewer の定義と、reviewer が呼ぶ script・文書の確認）。`retains_context` の申告          |
| `reviewer` Agent     | 対象と規範の読解、所見の判断、script 経由での所見の書き出し（[DES-084 §4.2][DLID-9g02qf2eewvf]）       |
| `/forge:review` 本体 | 依頼の公開、バックエンド選択、reviewer・evaluator の起動、所見と評価の吟味、修正、次ラウンド、終端処理 |

本体は reviewer を `forge:reviewer` として起動する。reviewer の定義が成立しているか、reviewer が呼ぶ script と読む文書が揃っているかの確認は、`agent-review` が可用性検査として持つ。

### 2.2 Agent 定義 DLID-82ad5ghtp1b3

`reviewer` はプラグインのカスタム Agent として同梱し、read-only であるための次の制約を Agent 定義の構築点 1 箇所へ置く（DLID-mgtyz9cxn57a）。

- `Write`、`Edit`、Notebook 編集、Agent 起動の各ツールを許可しない
- `Skill` を許可する。起動してよいのは、依頼が DLID で指す参照用の文書の位置を得る `/forge:resolve-db-ids` と、その手順が呼ぶ Skill だけである。それ以外の Skill の起動は、役割定義で禁じる。許可が要るのは、依頼が参照用の文書をパスではなく DLID で運び、reviewer が読む時点で位置を得るためである（[REQ-029 分割・検索・統合は本体の責務である][dl-qavcdy]）
- `Read`、`Grep`、`Glob`、`Bash` を許可する。`Bash` で実行してよいのは、reviewer が呼ぶ script（[DES-084 §6.6][DLID-ay2jzjm585n9]・[DES-084 §6.9][dl-bjp7y5]）と、`/forge:resolve-db-ids` の手順が指示するコマンドと、持ち分の変更の経緯を確かめる read-only git 照会だけである
- permission mode を `plan` とし、変更操作の承認要求へ昇格させない
- 役割を「所見の判断と、script 経由の書き出し」に限定し、修正やコミットを指示しない
- 環境から注入される `advisor` ツールの呼び出しを役割定義で禁じる（レビュー判断に不要であり、応答待ちがラウンド実行時間を浪費する。ツールは「他 Agent・Skill の起動禁止」に掛からないため個別に禁じる）

read-only git 照会は、`status`、`diff`、`show`、`log`、`merge-base`、`rev-parse`、`ls-files` などリポジトリを変更しない操作に限定する。`add`、`commit`、`checkout`、`switch`、`reset`、`clean`、`stash`、`rebase`、`merge`、`push` を含む変更操作を許可しない。

ツール制約とプロンプト指示の双方を設けるのは、役割の誤解による修正実行と、利用可能ツールの過剰付与を別々に防ぐためである。

reviewer には汎用コマンド実行を許可する。対象は本体が列挙して持ち分として渡す（[REQ-013 対象は、本体が列挙して持ち分として渡す][DLID-gnajrnjxg8a2]）ので、reviewer は対象を確定しない。許可が要るのは、所見を書き出す script を呼ぶためと、持ち分の変更の経緯を読み取りの git 操作で確かめるためである。これを外すと所見の書き出しが成立しない。役割定義には許可する git 操作の列挙と変更操作の禁止列挙を置く。

上記の役割定義とツール制約は違反を防ぐ手段であり、read-only の担保ではない。許可の単位が汎用である以上「読み取りだけ」を宣言する手段が無く、能力の限定では担保できない。

## 3. 可用性検査 DLID-4cx7ghbfm5vh

可用性検査（DLID-mq7ej90kpf23、DLID-qh457m7rp5gt）は Agent を起動せず、`reviewer.md` を読んで条件 1〜4 を、script と文書の存在を確かめて条件 5 を、個別に確認する。

1. 定義ファイルが存在し、名前が `reviewer` である
2. `tools` が `Read, Grep, Glob, Bash, Skill` と一致し、編集専用ツール・Agent 起動を含まない
3. `model: inherit` と `permissionMode: plan` がある
4. 役割が read-only の禁止列挙（他の Agent・Skill の起動の禁止は、`/forge:resolve-db-ids` とその手順が呼ぶ Skill だけを例外とする）と、許可する git 読み取り操作の列挙を規定し、所見の書き出しを script 経由と規定している。応答本文の宣言行や重大度マーカーを完了の条件にしていない
5. reviewer が呼ぶ script（依頼のパスを得る・所見を渡す・書き出しを終える・異常を伝える `reviewer_*` の 4 本と `resolve_review_docs.py`）、読む文書（`criteria/review_target_types.md`）、参照用の文書の位置を得る Skill とその script（`skills/resolve-db-ids/SKILL.md`・`scripts/doc_backend/locate_resolved_ids.py`）が、プラグイン内に存在する

汎用コマンド実行を許可していること自体は不足として扱わない（§2.2 のとおり、所見の書き出しと、持ち分の変更の経緯の確認に必要である）。検査は Agent 定義が意図どおりに書かれていることを確認する。

すべて満たせば `{"available": true, "missing": [], "retains_context": false}` を返す。1 つでも確かめられなければ、利用可能として扱わない（DLID-0drhsb4j2nsj）。不足は 1 件に畳み込まず、条件ごとに `axis`・`detail`・`remedy` を持つ要素として `missing` へ並べる。検査では Agent、ファイル、DB、プロセスを作成しない。

**`retains_context` は常に `false` である**。このバックエンドはラウンドごとに新しい reviewer を起動し、前ラウンドの transcript を渡さない。本体はこの値で流れを分ける（[REQ-029 本体は `retains_context` を得て分岐する][DLID-ev812da28dh4]）。値の宣言は `resolve_review_backend.py` が持ち（[DES-084 §6.7][DLID-07a0g1j2wgwg]）、可用性検査の申告はそれと一致させる。申告を誤ると、レビューの流れが reviewer の実態と食い違う。

別のバックエンドへ切り替えない。

## 4. 状態と資源 DLID-2pnw1jwfgczr

| 対象                | 保持     |
| ------------------- | -------- |
| Agent セッション    | しない   |
| ラウンド transcript | しない   |
| レビュー履歴        | しない   |
| DB レコード         | 作らない |
| 常駐プロセス        | 作らない |
| 解放すべき資源      | 持たない |

バックエンドは、上表のとおり資源を残さず（DLID-8drr6mxazr7n）、レビュー履歴を持たないので中断したレビューを再開する経路も持たない（DLID-dqwr8a58ab1k）。

依頼・所見・評価は、本体が管理する保持物であり（[DES-084 §5][DLID-ek3k12wtpgcr]・[DES-083 §5][DLID-j96wrjmt5338]）、バックエンドの状態ではない。バックエンドは、レビューの途中状態を持たない。

## 5. テスト設計 DLID-jpyr5zkgvxzj

下表は、受け入れ基準（DLID-7h61zq90ga5t）を確かめる。

| 対象           | 検証                                                                                      |
| -------------- | ----------------------------------------------------------------------------------------- |
| 可用性検査     | 定義・tools・permission mode・禁止列挙・script と文書の各不足を、副作用なく個別に報告する |
| 申告           | `retains_context` が常に `false` であり、`resolve_review_backend.py` の宣言と一致する     |
| read-only 制約 | 編集・外部書き込みツールが無く、変更 git 操作を許可していない                             |
| 非永続性       | 検査の後に DB、履歴ファイル、常駐プロセス、再利用可能な Agent 参照が残らない              |

可用性検査・read-only 制約・非永続性は、SKILL と Agent 定義の文面と frontmatter を見る lint で確かめる。
申告のうち `resolve_review_backend.py` の宣言との一致は、script の定数と突き合わせる契約テストで確かめる。

## 6. 未確定事項 DLID-0bwzvms367gn

なし。

[des-084]: ../../review/design/DES-084_reviewer_design.md "1d69446b097e DLID-j50s0xwkwx00"
[DLID-9g02qf2eewvf]: ../../review/design/DES-084_reviewer_design.md#42-reviewer-dlid-9g02qf2eewvf "625b8e0a4f82 DLID-9g02qf2eewvf"
[req-029]: ../../review/requirements/REQ-029_review_exchange.md "1b2838675bd4 DLID-5vrs9fnet7de"
[dl-qavcdy]: ../../review/requirements/REQ-029_review_exchange.md#分割検索統合は本体の責務である-dl-qavcdy "571d8b6b3f7c dl-qavcdy"
[DLID-ay2jzjm585n9]: ../../review/design/DES-084_reviewer_design.md#66-ラッパー-dlid-ay2jzjm585n9 "dc1447f49d85 DLID-ay2jzjm585n9"
[dl-bjp7y5]: ../../review/design/DES-084_reviewer_design.md#69-resolve_review_docspy-dl-bjp7y5 "d92523c6a2ac dl-bjp7y5"
[DLID-07a0g1j2wgwg]: ../../review/design/DES-084_reviewer_design.md#67-resolve_review_backendpy改修-dlid-07a0g1j2wgwg "ee2189f7932e DLID-07a0g1j2wgwg"
[DLID-ek3k12wtpgcr]: ../../review/design/DES-084_reviewer_design.md#5-json-dlid-ek3k12wtpgcr "d9a4eb18cdf9 DLID-ek3k12wtpgcr"
[DLID-j96wrjmt5338]: ../../review/design/DES-083_evaluator_perspective_design.md#5-json-dlid-j96wrjmt5338 "0e329a4f35cf DLID-j96wrjmt5338"
[DLID-gnajrnjxg8a2]: ../../forge/requirements/REQ-013_review_policy.md#対象は本体が列挙して持ち分として渡す-mandatory-dlid-gnajrnjxg8a2 "a4cf6f37e3d4 DLID-gnajrnjxg8a2"
[DLID-ev812da28dh4]: ../../review/requirements/REQ-029_review_exchange.md#本体は-retains_context-を得て分岐する-dlid-ev812da28dh4 "857aa8834b21 DLID-ev812da28dh4"
