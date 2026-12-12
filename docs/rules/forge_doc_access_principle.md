---
doc_link_id: DLID-1t0vpykg6nq6
---

# forge ドキュメントアクセス原則 DLID-8he86zf07kes

forge プラグインの**開発ルール**。forge 内部 (SKILL / agent / scripts) からドキュメントに**どう到達するか**を定める。配布物ではなく、この repo の開発者が遵守する設計原則。

## 3 つの経路のみ DLID-929mb459h5rq

| 経路                | 対象                                                                                                         | 方式                                                                                    |
| ------------------- | ------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------- |
| **A. 直接参照**     | forge 内蔵 docs (`plugins/forge/docs/*`、または参照元スキル自身の `plugins/forge/skills/{同一skill}/docs/*`) | パスを直接書く: `${CLAUDE_PLUGIN_ROOT}/docs/xxx.md` を Read                             |
| **B. クエリ**       | プロジェクト固有 spec / rules (`docs/specs/`, `docs/rules/`)                                                 | `/forge:query-db-specs` / `/forge:query-db-rules` を呼ぶ                                |
| **C. 生成した写し** | agent が必ず適用すべき forge 内蔵 docs（全対象に共通の規範など）                                             | 原本から機械生成した写しを agent 定義に埋め込む。原本との一致を lint が検査する（下記） |

**Route C は、読むかどうかを agent の判断に任せられない規範に限る。** agent は、読む動機がある場面（評価を書くときなど）にしか規範を読まないことが、実測で確かめられている。定義に書いた「読め」の指示では、読み飛ばしを防げない。写しは起動時の文脈に入るので、読み飛ばせない。

- 写しは原本から生成する（手で書かない・編集しない）。真実源は原本のままであり、写しと原本の一致を lint が検査する。決定論的な処理は script が担う（[deterministic_generation_spec.md][deterministic-generation-spec]）
- 写しの量は定義の文脈を占めるので、全対象に共通で、読み飛ばしが害になる規範に絞る。種別ごとに変わる文書は写さず、対象ごとの一覧を script が返し、agent が読む（Route A）

**Route A の範囲に注意**: `plugins/forge/skills/{skill}/docs/*` を直接参照してよいのは、**その skill 自身** から `${CLAUDE_SKILL_DIR}/docs/xxx.md` で参照する場合のみ。**別の skill から他 skill の `docs/*` を直接参照してはならない**（`docs/rules/plugin_implementation_guidelines.md`「スクリプトと文書の配置」参照）。複数 skill が必要とする文書は `plugins/forge/docs/*`（プラグイン共有）へ昇格する。

それ以外の経路 (例: session_dir / refs/*.yaml を介したファイル受け渡し) は採用しない。

## なぜこの 2 経路だけか DLID-pr0xgvwqs1d2

- **forge 内蔵 docs**: forge プラグイン自身のリリースで参照箇所と一緒に更新できる → 固定パスが腐らない → 直接参照が最短
- **プロジェクト spec/rules**: プロジェクト側で増減・改廃が頻繁 → 固定パスは腐る → クエリ動的発見が必要

## やってはいけない (アンチパターン) DLID-g38qcpvqmjmx

- **forge 内蔵 docs をクエリで探す**: 固定パスで済むのに動的解決を挟む冗長
- **プロジェクト spec/rules を配布物から参照する**: 禁止の範囲と例外は [plugin_implementation_guidelines.md][plugin-implementation-guidelines]「配布物は開発用の文書を参照しない」を参照
- **forge 内部ロジックを「内蔵 doc」として書く**: doc は宣言的に読み取るもの。手続きは SKILL.md / scripts に閉じる
- **agent への引数として `session_dir` を渡し、ファイル経由で結果を受ける**: Agent return value で代替可能で、第三の経路を作るだけ
- **他 skill の `docs/*` を直接参照する**: 参照元 skill の視点では無断参照であり、参照先 skill のディレクトリ構成が変わると静かに壊れる。詳細は [plugin_implementation_guidelines.md][plugin-implementation-guidelines]「スクリプトと文書の配置」を参照。複数 skill が必要とする文書はプラグイン共有 `plugins/forge/docs/*` へ昇格する

## 文書検索 backend の必須の wrapper [MANDATORY] DLID-mxfwahv3vq7d

経路 B の wrapper は、`query-db-rules`・`query-db-specs`・`update-db-rules`・`update-db-specs`・`update-db-links`・`resolve-db-ids`・`find-db-referrers` の 7 スキルと、それらが使う `plugins/forge/scripts/doc_backend/` である。backend は、wrapper が呼び出す外部の文書検索の実装を指す。backend は doc-link の 1 本である。

wrapper は、文書の置き場（`.doc_structure.yaml`）の解決を隠すためにある。置き場の解決を要する操作は、**必ず wrapper を使う**。

| 操作                                   | 必ず使う wrapper                     |
| -------------------------------------- | ------------------------------------ |
| 文書の検索                             | `query-db-rules`・`query-db-specs`   |
| 識別子の付与と索引の構築               | `update-db-rules`・`update-db-specs` |
| 参照の検査と、title の無い参照への記入 | `update-db-links`                    |
| 計画書の識別子の解決と、行の範囲の取得 | `resolve-db-ids`                     |
| 識別子を参照している箇所の照会         | `find-db-referrers`                  |

- wrapper 以外の SKILL.md・agent・SKILL が読む手順文書は、上の操作のために backend のスキルを直接呼ばない。上の操作を担う backend のスキル（検索・識別子の付与・索引の構築・参照の検査・参照元の照会）の名前を書かない。backend の名前が文脈にあると、AI は wrapper を通らずに直接呼び、置き場の解決が静かに抜けるためである
- 置き場の解決を要しない backend のスキル（識別子の解決・発行など）は、wrapper 以外からも参照し、直接呼んでよい。隠すものが無いからである
- backend が索引のために文書へ機械的に書き込む値は、この決まりの対象外である。frontmatter の文書 ID のキーと値、見出しの行末の識別子、参照（リファレンスリンクの定義）の title がこれに当たる。配布物の内蔵文書にも書き込まれる。執筆者がこれらを本文で説明するときは「文書検索のための識別子」と書く
- 文書が backend を説明する場所は、層ごとに次の 1 箇所とする。他の文書は backend の名前を書かず、必要ならその 1 箇所を指す

| 層               | backend を説明する場所                                                                       |
| ---------------- | -------------------------------------------------------------------------------------------- |
| 配布物           | wrapper の SKILL.md                                                                          |
| 利用者向けの文書 | [doc-link の導入と設定の案内][setup-doc-link]（と、その翻訳）                                |
| 仕様             | wrapper の要件定義書と設計書（[REQ-014][req-014] / [DES-057][des-057] / [DES-001][des-001]） |
| `CLAUDE.md`      | Project Overview の説明                                                                      |

## 外部利用 (参考) DLID-e7nh82xy2fe0

プロジェクト側ユーザーが forge 内蔵 docs を読みたい場合は `/forge:query-forge-rules` を使う。これは forge 内部の使い方ではなく、forge を外から利用するための入口で本原則の対象外。

[setup-doc-link]: ../readme/setup-doc-link.md
[req-014]: ../specs/doc-db/requirements/REQ-014_doc_link_search_wrapper_spec.md "73b9ae6dcc55 DLID-0nfgax46wehg"
[des-057]: ../specs/doc-db/design/DES-057_doc_link_search_wrapper_design.md "e29a3cd53815 DLID-5k6jt9qvf60d"
[des-001]: ../specs/forge/design/DES-001_forge_query_abstraction_design.md "dbcc7dbe117d DLID-d9fpywv4txra"
[plugin-implementation-guidelines]: plugin_implementation_guidelines.md "231d1a822305 DLID-jzs5n6cre1jh"
[deterministic-generation-spec]: ../../plugins/forge/docs/deterministic_generation_spec.md "75383cc8c6d8 DLID-tm2m7nv23dqd"
