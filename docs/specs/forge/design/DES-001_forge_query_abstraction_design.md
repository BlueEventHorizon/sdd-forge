---
doc_link_id: DLID-d9fpywv4txra
---

# DES-001 文書検索ラッパー（forge → doc-link）設計書 DLID-7gy2qvdh449y

## 1. 概要 DLID-ydzpz760snsr

forge は文書検索（ルール・仕様の発見）と索引更新を、外部プラグイン doc-link
（[BlueEventHorizon/doc-link](https://github.com/BlueEventHorizon/doc-link)）に委譲する。
forge 自身は検索・索引生成を実装せず、`plugins/forge/skills/` 配下の 4 つのラッパー SKILL が
doc-link の SKILL を呼んで実行する。検索基盤（doc-db か ToC）の選択は doc-link が所有する。

本設計が所有するのは、4 SKILL の抽象（スキル一覧・引数・出力契約・SKILL 契約）である。
doc-link との接し方と各経路の処理は [DES-057][des-057] が所有する。
設定ファイルの入れ物の規約は DES-061 が所有する。

---

## 2. スキル一覧 DLID-pjt0tkpp21dn

| Skill 名                   | 役割                                                     | category              | user-invocable |
| -------------------------- | -------------------------------------------------------- | --------------------- | -------------- |
| `/forge:query-db-rules`    | ルール文書を検索しパスリストを返す                       | rules                 | true           |
| `/forge:query-db-specs`    | 仕様文書を検索しパスリストを返す                         | specs                 | true           |
| `/forge:update-db-rules`   | ルール文書の検索インデックスを最新化する                 | rules                 | true           |
| `/forge:update-db-specs`   | 仕様文書の検索インデックスを最新化する                   | specs                 | true           |
| `/forge:update-db-links`   | 参照の検査と、title の無いリンクの定義への title の記入  | specs / rules（引数） | true           |
| `/forge:resolve-db-ids`    | 文書検索のための識別子を、文書のパスと行の範囲へ解決する | （問わない）          | false          |
| `/forge:find-db-referrers` | 文書検索のための識別子を参照している箇所を求める         | specs / rules（引数） | false          |

各 SKILL は category を固定する。category は doc-link の ToC 識別キーになる（[DES-057][des-057] §4.1・§5）。

検索・索引更新の 4 SKILL は `user-invocable: true`。ユーザーが直接 `/forge:query-db-rules` 等を起動する運用も許容しつつ、forge の他 SKILL（review / start-* /
create-requirements-from-plan-mode 等）から `Skill` ツール経由で呼ばれる。`resolve-db-ids` は、計画書と設計書の識別子を解決するために start-plan・start-implement から呼ばれる専用の SKILL であり、`user-invocable: false` とする。category を固定しない（識別子はどの category の文書のものでも解決できる）。`find-db-referrers` は、要件の節を参照している設計の節を求めるために start-design・start-plan から呼ばれる専用の SKILL であり、`user-invocable: false` とする。category は引数で受け取る（[DES-057][des-057] §3.5）。

各 SKILL の `scripts/` 配下の SKILL 固有 wrapper は、category を固定し、当該 SKILL が必要とする操作だけを
公開する（wrapper と共有 CLI の設計は [DES-057][des-057] §3.2）。

---

## 3. query 系（query-db-rules / query-db-specs） DLID-znnpebr7dff1

### 引数 DLID-pp87841fj7g2

| 引数     | 必須 | 説明                             |
| -------- | ---- | -------------------------------- |
| `{task}` | 必須 | 検索クエリ（タスク記述・自然文） |

`{task}` が空、または空白だけのときは、`doc-link:query-docs` を呼ばず、検索のタスクが無いことを伝えて明示エラーとする（[REQ-014][req-014] FNC-002）。親の文脈から補わない。検索していないので、空の結果で代えない。

### 実行フロー DLID-zz92w9m4ase9

1. `doc-link:query-docs` を 1 回呼ぶ。検索基盤の選択、索引の鮮度の検査、古いときの再構築の確認は、
   doc-link が行う（[DES-057][des-057] §4.1〜§4.3）。
2. 返った検索結果を、出力形式へ整える（[DES-057][des-057] §4.5）。

   **query は索引を整備する手順を持たない**（[REQ-014][req-014] FNC-002）。索引の維持は update 系（§4）の責務である。
   索引が未整備で検索が成立しない場合のみ、承認を得たうえで、update 系 SKILL へ整備を委譲する
   （[DES-057][des-057] §4.4）。
3. doc-link の SKILL を起動できなければ、導入状態の確認を促して明示エラーとする。grep 等による代替検索は行わない。

### 出力契約 DLID-hd1qxqjh75zb

応答の先頭は `Required documents:` 形式のパスリスト（プロジェクトルート相対）。この形式は script が構築し、
SKILL は自分で組み立てない。
この形式は検索基盤によらない（NFR-002 の互換性は [REQ-014][req-014] が規定する）。

### SKILL 契約 [MANDATORY] DLID-t4aqg7pynjpc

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

update 系は引数を受け付けない（[REQ-014][req-014] NFR-002）。

1. 索引入力を準備する（dprint の適用と、`.doc_structure.yaml` からの対象指定の解決）。
2. `doc-link:embed-dlid` で、対象文書に DLID を付与する。
3. `/forge:update-db-links` に category を渡し、参照の title を書く（[DES-057][des-057] §3.4）。title は文書の中身なので、索引の構築より前に書く。
4. `doc-link:index-docs` で、索引を構築する（[DES-057][des-057] §5）。

`allowed-tools: Read, Bash, Skill`。

### desired-state DLID-gxf4s9c3mwx4

対象集合の正は `.doc_structure.yaml` である。渡した対象指定が当該の索引の完全な desired state であり、
含まれないパスは索引から切り離される。

---

## 5. 前提 DLID-ygc32kzymb13

- doc-link の SKILL を起動できること。可用性はバージョンではなく、起動できるかで判定する
  （[DES-057][des-057] §2.2・[REQ-014][req-014] 前提条件）。起動できないときは失敗する。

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
[des-057]: ../../doc-db/design/DES-057_doc_link_search_wrapper_design.md "e29a3cd53815 DLID-5k6jt9qvf60d"
[req-014]: ../../doc-db/requirements/REQ-014_doc_link_search_wrapper_spec.md "73b9ae6dcc55 DLID-0nfgax46wehg"
