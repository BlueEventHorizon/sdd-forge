---
doc_link_id: DLID-n5fcf1vc0fks
---

# ADR-093 remove-doc-backend-switching の決定記録 DLID-3b38rwcnvjbw

## 1. 文書検索の backend を doc-link の 1 本にする DLID-hjp631sr578n

### 1.1 コンテキスト DLID-t8s7mmadhnjh

forge の文書検索 wrapper（`query-db-rules` / `query-db-specs` / `update-db-rules` / `update-db-specs`）は、doc-db と doc-link を別々の backend として扱い、forge が順序リストに従って選ぶ作りだった。選択のために、優先指定の設定、可用性判定、doc-db への直接通信、doc-db 用の同期・検索の script を forge が持っていた。

doc-link 0.2.0 で前提が変わった。

- doc-link が、doc-db と ToC のどちらを検索基盤にするかを、設定ファイル（`.doc-link/config.json` の `backend`。`"auto"` か `"toc"`）と doc-db への接続の可否で決める。doc-db の起動の確認、再接続、索引の同期も doc-link が行う
- そのため、forge の選択機構は doc-link の切り替えと二重になる

doc-db を使った検索は、forge の規約（取りこぼしを出さないこと。false negative 厳禁）を満たさない。doc-link が doc-db で検索すると、結果は上位の件数に限られ、関連度は `maybe` の固定になる。doc-db 側にも、件数が文書数でなく chunk 数であること、関連度のしきい値が無いことの課題がある（doc-db-mcp-server の Issue #13）。`"toc"` は、rules（9 文書）と specs（46 文書）で、doc-db へ接続せずに検索が最後まで成功することを確認した。

要件へ戻さず設計書で扱うのは、検索基盤を誰が選ぶかが、利用者が見る機能の手段（How）であり、要件（[REQ-014][req-014]）は結果の形と、取りこぼしを利用者へ伝えることを定めるためである。

### 1.2 決定 DLID-z3ah6mf8z4bn

forge の文書検索 wrapper は、検索と索引更新の backend を doc-link の 1 本とする。

- forge は、検索基盤（doc-db か ToC）を選ばない。選択と切り替えは doc-link が所有する
- forge は、backend の順序・優先指定（`.claude/.forge.yaml` の `doc_backend`）・backend を指定する引数・doc-db の可用性判定・doc-db との直接通信を持たない
- forge を使うプロジェクトでは、検索で取りこぼしを出さないために、検索基盤を ToC に固定する。固定は、doc-link が公開する設定の入口（`doc-link:config-backend`）で、利用者が行う。forge は設定ファイルを書かず、利用者向けの案内でその手順を示す

設計は [DES-057][des-057]、要件は [REQ-014][req-014] が定める。

### 1.3 検討した代替案 DLID-cc4p747ddj1k

| 代替案                                                                                          | 棄却理由                                                                                                                                                                                                                                                                                                                                                                                            |
| ----------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 現状維持。forge が backend の選択機構を持ち続け、doc-link とは別の backend として doc-db を選ぶ | 前提は、doc-link 0.2.0 が doc-db を含む検索基盤の切り替えを所有していること。forge の選択と doc-link の切り替えが二重になり、同じ役割のものが並ぶ。さらに、doc-db を使った検索は、結果が上位の件数に限られ関連度が固定されるため、取りこぼしを出さない規約を満たせない。doc-link が切り替えを持たなくなる、または doc-db の検索が件数制限と関連度の固定を解消するなら、この理由は再検討の対象になる |
| forge が `.doc-link/config.json` を直接書き、検索基盤を ToC に固定する                          | 設定ファイルの書式の持ち主は doc-link であり、forge が直接書くと書式の変更で壊れる。他のスキルへの窓口を SKILL だけにする規約とも合わない。doc-link に設定を書く公開された入口を求める Issue（BlueEventHorizon/doc-link の Issue #28）を起票した。その後、doc-link が入口（`doc-link:config-backend`）を提供した。利用者向けの案内は、その入口を使う手順を示す                                      |

### 1.4 影響 DLID-6mzgpvymsv9g

- 利用者は、ToC への固定のために、`doc-link:config-backend` で設定する必要がある。固定の設定が無い環境で doc-db が使われると、結果は上位の件数に限られ取りこぼしうる。この場合、forge は doc-link が返した事実を、結果とともに利用者へ伝える
- `.claude/.forge.yaml` 全体が forge の対応する YAML サブセットの範囲内なら、残っている `doc_backend` は無視され、指定は効果を持たない。`doc_backend` 内にサブセット外の構文があれば、設定ファイル全体の解析が失敗する（[DES-057 設定の廃止][DLID-s1kgjnv5dn9t]）

[req-014]: ../../doc-db/requirements/REQ-014_doc_link_search_wrapper_spec.md "4744fcbbc979 DLID-0nfgax46wehg"
[des-057]: ../../doc-db/design/DES-057_doc_link_search_wrapper_design.md "3dbce923f899 DLID-5k6jt9qvf60d"
[DLID-s1kgjnv5dn9t]: ../../doc-db/design/DES-057_doc_link_search_wrapper_design.md#23-設定の廃止-dlid-s1kgjnv5dn9t "6559ce2748dd DLID-s1kgjnv5dn9t"
