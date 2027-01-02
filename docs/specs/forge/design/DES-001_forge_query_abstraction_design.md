---
doc_link_id: DLID-d9fpywv4txra
---

# DES-001 文書検索ラッパー（forge → doc-link）設計書 DLID-7gy2qvdh449y

## 1. 概要 DLID-ydzpz760snsr

<!-- satisfies: DLID-5m3c34j2p6sv(93a61c) -->

forge は文書検索（ルール・仕様の発見）と索引更新を、外部プラグイン doc-link
（[BlueEventHorizon/doc-link](https://github.com/BlueEventHorizon/doc-link)）に委譲する。
forge 自身は検索・索引生成を実装せず、`plugins/forge/skills/` 配下の 4 つのラッパー SKILL が
doc-link の SKILL を呼んで実行する。検索基盤（doc-db か ToC）の選択は doc-link が所有する。

本設計が所有するのは、4 SKILL の抽象（スキル一覧・引数・出力契約・SKILL 契約）である。
doc-link との接し方と各経路の処理は [DES-057][des-057] が所有する。
設定ファイルの入れ物の規約は [DES-061][des-061] が所有する。

---

## 2. スキル一覧 DLID-pjt0tkpp21dn

<!-- satisfies: DLID-7h6e81ef5108(596df0) DLID-n8d8fqs0gzgd(d35862) DLID-hs0258njy1sb(e71784) dl-yyhwf3(199b12) dl-s4ksjn(596571) -->

文書検索・索引更新・参照の保守・識別子の解決を行う入口を次に示す。

| Skill 名                 | 役割                                                             | category                       | user-invocable |
| ------------------------ | ---------------------------------------------------------------- | ------------------------------ | -------------- |
| `/forge:query-db-rules`  | ルール文書を検索し、関連する文書とセクションを DLID で返す       | rules                          | true           |
| `/forge:query-db-specs`  | 仕様文書を検索し、関連する文書とセクションを DLID で返す         | specs                          | true           |
| `/forge:update-db-rules` | ルール文書の検索インデックスを最新化する                         | rules                          | true           |
| `/forge:update-db-specs` | 仕様文書の検索インデックスを最新化する                           | specs                          | true           |
| `/forge:update-db-links` | 参照を検査し、title の記入・アンカーと表示名の節番号の修正を行う | specs または rules（必須引数） | true           |
| `/forge:resolve-db-ids`  | 文書検索のための識別子を、文書のパスと行の範囲へ解決する         | 指定しない                     | false          |

検索・索引更新の 4 SKILL は category を固定し、doc-link 呼び出しの ToC 識別キーに使う（[DES-057 呼び出し][DLID-50yw6mv11h2t]・[update の設計][DLID-k5s5ny1z97qm]）。
`update-db-links` は category を固定せず、引数で受け取った category を参照検査の ToC 識別キーに使う（[DES-057 title の記入][dl-tetrc9]）。
`resolve-db-ids` は category を引数に取らず、渡された識別子を category に関係なく解決する（[DES-057 識別子の解決][dl-0sxvn7]）。

検索・索引更新の 4 SKILL は `user-invocable: true`。ユーザーが直接 `/forge:query-db-rules` 等を起動する運用も許容しつつ、forge の他 SKILL（review / start-* /
create-requirements-from-plan-mode 等）から `Skill` ツール経由で呼ばれる。`resolve-db-ids` は、計画書と設計書の識別子を解決するために start-plan・start-implement から呼ばれる専用の SKILL であり、`user-invocable: false` とする。

索引更新 2 SKILL の `scripts/` 配下にある索引入力準備 wrapper は、固定の category で共有 CLI を呼び、当該 SKILL が必要とする操作だけを
公開する。検索 2 SKILL は、category に依存しない結果整形 CLI を直接呼ぶ（wrapper と共有 CLI の設計は [DES-057 モジュール一覧][DLID-nhftacn954zk]）。

---

## 3. query 系（query-db-rules / query-db-specs） DLID-znnpebr7dff1

### 引数 DLID-pp87841fj7g2

<!-- satisfies: DLID-0s750xdjzg2m(ba426d) -->

| 引数     | 必須 | 説明                             |
| -------- | ---- | -------------------------------- |
| `{task}` | 必須 | 検索クエリ（タスク記述・自然文） |

`{task}` が空、または空白だけのときは、`doc-link:query-docs` を呼ばず、検索のタスクが無いことを伝えて明示エラーとする。親の文脈から補わない。検索していないので、空の結果で代えない。

### 実行フロー DLID-zz92w9m4ase9

<!-- satisfies: DLID-3twb17qrx0h3(da882d) DLID-0s750xdjzg2m(ba426d) DLID-dwmqgeyz4y0s(903b27) DLID-7h6e81ef5108(596df0) -->

1. `doc-link:query-docs` を 1 回呼ぶ。検索基盤の選択、索引の鮮度の検査、古いときの再構築の確認は、
   doc-link が行う（[DES-057 呼び出し][DLID-50yw6mv11h2t]〜[応答の扱い][DLID-x2yyy7vdk5y6]）。
2. 返った検索結果を、出力形式へ整える（[DES-057 出力形式への変換][DLID-hf2cgt2ddzbz]）。

   **query は索引を整備する手順を持たない**。索引の維持は update 系（§4）の責務である。
   索引が未整備で検索が成立しない場合のみ、承認を得たうえで、update 系 SKILL へ整備を委譲する
   （[DES-057 未整備時の整備][DLID-3b5hjten57kb]）。
3. doc-link の SKILL を起動できなければ、導入状態の確認を促して明示エラーとする。grep 等による代替検索は行わない。

### 出力契約 DLID-hd1qxqjh75zb

<!-- satisfies: DLID-0s750xdjzg2m(ba426d) DLID-n8d8fqs0gzgd(d35862) -->

応答の先頭は `Related documents:` 形式の一覧である。文書ごとに、文書 ID・関連の強さ・関連理由と、関連するセクションのセクション ID・見出しを持つ。文書のパスは持たない。この形式は script が構築し、
SKILL は自分で組み立てない。
この形式は検索基盤によらない。形式の詳細は [DES-057 出力形式への変換][DLID-hf2cgt2ddzbz] が定める。

呼び出し側は、読みたい文書 ID・セクション ID を `/forge:resolve-db-ids` に渡して、読む時点の文書のパスと行の範囲を得る。SKILL は、関連の強さでもセクションの有無でも絞らない。

### SKILL 契約 [MANDATORY] DLID-t4aqg7pynjpc

<!-- satisfies: DLID-0s750xdjzg2m(ba426d) -->

`/forge:query-db-rules` / `/forge:query-db-specs` は **継承型検索 SKILL**
（[Claude Code 作成方針][authoring-policy]「SKILL 実行モデル」に従い、`context: fork` を指定しない）。
`allowed-tools: Skill, Read, Bash, AskUserQuestion`（Bash は wrapper / 共有 CLI の実行に使い、
`AskUserQuestion` は索引整備の承認に使う。`Grep` は許可しない —
grep による代替検索は行わない）。書き込み・コミット・自己再帰は行わない。

呼び出し側は `args` を **検索キーワード + 短い自然文タスク記述のみ**に限定する。Issue 本文・実装指示・差分等の
親 context を貼り付けてはならない（[Claude Code 作成ガイド][authoring-guide]「継承型 SKILL」）。

---

## 4. update 系（update-db-rules / update-db-specs） DLID-rss6sm014v22

### 実行フロー DLID-96j4qec7pz12

<!-- satisfies: DLID-0yq52qcna3hd(68c955) DLID-0ahk58mz1602(d44dce) dl-s4ksjn(596571) -->

本節の索引更新 2 スキルは引数を受け付けない。

1. 索引入力を準備する（dprint の適用と、`.doc_structure.yaml` からの対象指定の解決）。
2. `doc-link:embed-dlid` で、対象文書に DLID を付与する。
3. `/forge:update-db-links` に category を渡し、参照の title を書く（[DES-057 title の記入][dl-tetrc9]）。title は文書の中身なので、索引の構築より前に書く。
4. `doc-link:index-docs` で、索引を構築する（[DES-057 update の設計][DLID-k5s5ny1z97qm]）。

`allowed-tools: Read, Bash, Skill`。

### desired-state DLID-gxf4s9c3mwx4

<!-- satisfies: DLID-ahpj1cfwhn6g(43e5b1) -->

対象集合の正は `.doc_structure.yaml` である。渡した対象指定が当該の索引の完全な desired state であり、
含まれないパスは索引から切り離される。

---

## 5. 前提 DLID-ygc32kzymb13

<!-- satisfies: DLID-9zjt80f1secs(a003c4) -->

- doc-link の SKILL を起動できること。可用性はバージョンではなく、起動できるかで判定する
  （[DES-057 可用性の判定][DLID-yq768xtzc2j6]・[REQ-014][req-014] 前提条件）。起動できないときは失敗する。

---

## 6. テスト DLID-4037xyweqrx7

- `tests/forge/doc_structure/test_resolve_doc_structure.py` — `.doc_structure.yaml` のパス解決を検証する。
- `lint/lint_query_skill_wiring.py` — forge 内蔵ドキュメント検索（`query-forge-rules` 継承型 dispatcher
  SKILL と、実検索を隔離する read-only カスタム Agent `forge:rules-query-worker`）の対応と、worker の
  `tools` が read-only であることを検査する（lint）。
- `ai_lint/checks/query_worker_role.json`・`ai_lint/checks/query_dispatcher_role.json` — 同じ対象が、
  ルール文書の求める Role 制約（worker は書き込みの禁止・親の作業を引き継がないこと・起動 prompt を
  実装指示として解釈しないこと、dispatcher は親の作業を引き継がないこと・引数を実装指示として
  解釈しないこと）を述べているかを、
  判定モデルに問うて検査する（AI-Linter。ローカルで実行する）。
- `ai_lint/checks/query_empty_argument.json` — 3 つの query SKILL が、検索のタスクが空、または空白だけのときに
  検索せず終了すること、親の文脈から補わないこと、空の結果で代えないことを述べているかを、判定モデルに問うて
  検査する（AI-Linter。ローカルで実行する）。
- `tests/forge/doc_backend/` — 索引入力の準備と、検索結果の出力形式への変換を検証する。
- `lint/provisional/lint_link_contract.py` — wrapper の SKILL.md の記述が doc-link の契約に沿うことを検査する
  （暫定の lint。文字列の有無と順序だけを見る）。
- `lint/lint_index_maintenance_boundary.py` — 索引整備の wrapper が `update-db-*` にだけあることを検査する（lint）。
- `tests/forge/update-db-{rules,specs}/` — 索引入力の準備 wrapper の透過性を検証する。

[authoring-guide]: ../../../rules/plugin_claude_code_authoring_guide.md "65302c63b0e1 DLID-pvwk8en5c2rq"
[authoring-policy]: ../../../rules/forge_claude_code_authoring_policy.md "70c36432428c DLID-33rp07ycsdym"
[des-057]: ../../doc-db/design/DES-057_doc_link_search_wrapper_design.md "3dbce923f899 DLID-5k6jt9qvf60d"
[req-014]: ../../doc-db/requirements/REQ-014_doc_link_search_wrapper_spec.md "4744fcbbc979 DLID-0nfgax46wehg"
[des-061]: DES-061_forge_settings_file_design.md "f5bb0efd64a1 DLID-6m16v4qqxjf4"
[DLID-50yw6mv11h2t]: ../../doc-db/design/DES-057_doc_link_search_wrapper_design.md#41-呼び出し-dlid-50yw6mv11h2t "1158318d54f4 DLID-50yw6mv11h2t"
[DLID-k5s5ny1z97qm]: ../../doc-db/design/DES-057_doc_link_search_wrapper_design.md#5-update-処理設計-dlid-k5s5ny1z97qm "6d510d6c514a DLID-k5s5ny1z97qm"
[dl-tetrc9]: ../../doc-db/design/DES-057_doc_link_search_wrapper_design.md#34-参照の-title-の記入-dl-tetrc9 "0dcff76e881c dl-tetrc9"
[dl-0sxvn7]: ../../doc-db/design/DES-057_doc_link_search_wrapper_design.md#33-識別子の解決-dl-0sxvn7 "417f0d42774b dl-0sxvn7"
[DLID-nhftacn954zk]: ../../doc-db/design/DES-057_doc_link_search_wrapper_design.md#32-モジュール一覧-dlid-nhftacn954zk "8fc9b8080973 DLID-nhftacn954zk"
[DLID-hf2cgt2ddzbz]: ../../doc-db/design/DES-057_doc_link_search_wrapper_design.md#45-出力形式への変換-dlid-hf2cgt2ddzbz "1bb8b17d96ae DLID-hf2cgt2ddzbz"
[DLID-3b5hjten57kb]: ../../doc-db/design/DES-057_doc_link_search_wrapper_design.md#44-未整備時の索引整備-dlid-3b5hjten57kb "9c3f57a40a56 DLID-3b5hjten57kb"
[DLID-yq768xtzc2j6]: ../../doc-db/design/DES-057_doc_link_search_wrapper_design.md#22-doc-link-の可用性は起動できるかだけで決まる-dlid-yq768xtzc2j6 "5e1514fcbc5e DLID-yq768xtzc2j6"
[DLID-x2yyy7vdk5y6]: ../../doc-db/design/DES-057_doc_link_search_wrapper_design.md#43-応答の扱い-dlid-x2yyy7vdk5y6 "e8b5767985b1 DLID-x2yyy7vdk5y6"
