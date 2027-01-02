# doc-link-dlid 実装戦略

## 調査した範囲

文書の検索（`/forge:query-db-specs`・`/forge:query-db-rules`）は、利用者の承認を得て省いた。代わりに、要件定義書の対象の表が挙げる仕様と、変える対象に当たるルールを直接読んだ。

| 対象                                                                                              | 状態                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| ------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| DES-102_dlid_operation_design.md                                                                  | 読んだ（全文）                                                                                                                                                                                                                                                                                                                                                                                                                                                                               |
| REQ-047_dlid_operation_spec.md                                                                    | 読んだ（全文）                                                                                                                                                                                                                                                                                                                                                                                                                                                                               |
| REQ-048_doc_link_dlid_glossary.md                                                                 | 読んだ（全文）                                                                                                                                                                                                                                                                                                                                                                                                                                                                               |
| REQ-014_doc_link_search_wrapper_spec.md                                                           | 読んだ（一本化・識別子の解決・title の記入の節と、`resolve-db-ids` を含む行）                                                                                                                                                                                                                                                                                                                                                                                                                |
| REQ-024_implementation_plan_spec.md                                                               | 読んだ（トレーサビリティの保持の節）                                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| REQ-034_start_implement_spec.md                                                                   | 読んだ（任せる前の把握と準備、タスクコンテキストの節）                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| REQ-037_link_requirements_overview_spec.md                                                        | 読んだ（全文。未実装）                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| REQ-038_link_requirements_spec.md                                                                 | 読んだ（全文。未実装）                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| REQ-044_use_update_links_spec.md                                                                  | 読んだ（全文。未実装）                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| DES-018_create_design_workflow_design.md                                                          | 読んだ（対応と漏れの検出に触れる行）                                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| DES-019_create_plan_workflow_design.md                                                            | 読んだ（対応と漏れの検出に触れる行）                                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| DES-057_doc_link_search_wrapper_design.md                                                         | 読んだ（識別子の解決・title の記入の節）                                                                                                                                                                                                                                                                                                                                                                                                                                                     |
| DES-074_plan_format_design.md                                                                     | 読んだ（漏れの検出の節）                                                                                                                                                                                                                                                                                                                                                                                                                                                                     |
| DES-088_start_implement_design.md                                                                 | 読んだ（必読収集の土台の節と、対応に触れる行）                                                                                                                                                                                                                                                                                                                                                                                                                                               |
| plugin_implementation_guidelines.md                                                               | 読んだ                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| forge_doc_access_principle.md                                                                     | 読んだ                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| forge_agent_data_exchange_rules.md                                                                | 読んだ                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| plugin_script_error_output_rules.md                                                               | 読んだ                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| 逆引き: `markdown_links`・`markdown_sections`（plugins・.claude・lint・tests・ai_lint・ai_tests） | `trace_links.py`・`locate_resolved_ids.py`・`apply_link_titles.py`・`collect_required_reading.py` と、それぞれのテスト。`lint/adr_rules.py` の `markdown_links` は同名の別の関数で、影響しない                                                                                                                                                                                                                                                                                               |
| 逆引き: `resolve-db-ids`（同上と docs/rules・docs/readme・README）                                | SKILL: `query-db-rules`・`query-db-specs`・`start-design`・`start-plan`・`start-implement`。手順文書: `start-requirements` の 3 件と `start-uxui-design` の 1 件。ほかに `format_link_result.py` の説明、`lint_backend_reference_boundary.py`、`forge_doc_access_principle.md`、`setup-doc-link.md` と日本語版                                                                                                                                                                               |
| 逆引き: `trace_links`                                                                             | `start-design`・`start-plan` の SKILL と、`tests/forge/plan/test_trace_links.py`                                                                                                                                                                                                                                                                                                                                                                                                             |
| 逆引き: `update-db-links`                                                                         | `update-db-rules`・`update-db-specs`・README と英語版・`setup-doc-link.md` と日本語版・lint                                                                                                                                                                                                                                                                                                                                                                                                  |
| 逆引き: 「直書き」「DLIDリンク」「本文に直接書く」                                                | 配布文書: `design_method.md`・`design_principles_spec.md`・`document_management_spec.md`・`document_style_guide.md`・`plan_principles_spec.md`・`requirement_format.md`・`spec_design_boundary_spec.md`・`criteria/review_criteria_design.md`・`agents/executor.md`・`onboarding/copy_block.md`。案内: `guide_create_docs_ja.md` と英語版 `guide_create_docs.md`（どちらも 2 行）。script の説明: `plan_contract.py`・`plan_inspection.py`・`update_plan_status.py`・`build_task_context.py` |
| 逆引き: 節番号の入った表示名（`[… §3.4][…]`）                                                     | 50 ファイル、197 行。うち配布文書が 22 ファイル                                                                                                                                                                                                                                                                                                                                                                                                                                              |

## 既存実装との不一致

| 既存実装                                                               | 新仕様との食い違い                                                                                                          | 処置                                                                       |
| ---------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------- |
| `scripts/plan/trace_links.py`                                          | 設計書の本文を自分で読み、本文の識別子で対応を数える。HTML コメントの中の識別子も数えるので、宣言も本文の識別子も区別しない | 修正（入力を doc-link の結果ファイルに替える。計画書との突き合わせは残す） |
| `skills/start-design/SKILL.md`                                         | 本文に識別子を書くよう指示する                                                                                              | 修正                                                                       |
| `skills/start-plan/SKILL.md`                                           | 漏れの検査を、2 回の承認の後に行う。見直しの検査が無い                                                                      | 修正（戦略の策定の前に検査を足す）                                         |
| `skills/update-db-specs/SKILL.md`                                      | 要件が変わったことを知らせない                                                                                              | 修正                                                                       |
| 配布文書 8 件と `onboarding/copy_block.md`                             | 本文に識別子を書く決まりを定める                                                                                            | 修正（決まりの本文は `design_method.md` の 1 か所に置く）                  |
| `scripts/doc_backend/locate_resolved_ids.py`・`skills/resolve-db-ids/` | 見出しの文字列で位置を求める。doc-link が同じ結果を返す                                                                     | 削除                                                                       |
| `collect_required_reading.py`                                          | 本文の識別子とリンクを区別せず、どちらも満たす要件として渡す                                                                | 修正                                                                       |
| `build_task_context.py` と入力の雛形、`agents/executor.md`             | 参照する文書を渡す欄が無い                                                                                                  | 修正                                                                       |
| `skills/update-db-links/scripts/apply_link_titles.py`                  | 参照の定義を自分で書き直す。表示名の節番号も直す                                                                            | 削除                                                                       |
| `scripts/markdown_links.py`・`scripts/markdown_sections.py`            | 見出し・リンク・識別子を自分で解釈する                                                                                      | 削除（使う側がすべて移った後）                                             |
| 本文に識別子のある設計書（実測で 285 か所。すべて要件の節を指す）      | 対応が宣言に無い                                                                                                            | 修正（移行のスキルで移す）                                                 |

**方針**: 判定と突き合わせは今の script を直して使い、文書を読む部分だけを doc-link の結果に置き換える。移った部分は、その場で消す。

**依存により残す旧実装**: なし。本 feature の外で、消す実装に依存するものは無い。

## 既存の実装の使い方と、新しく作るもの

| 実現すること                         | 扱い       | 現行の実装                                       | 同じ役割を探した語と範囲（新しく作るとき）                                                                                                                    |
| ------------------------------------ | ---------- | ------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 文書の置き場と feature の解決        | 使う       | `scripts/doc_structure/resolve_doc_structure.py` | —                                                                                                                                                             |
| 一時マーカーと文書の種別の読み取り   | 使う       | `feature_marker.py`・`spec_type.py`              | —                                                                                                                                                             |
| 計画書の読み込みと検査               | 使う       | `plan_contract.py`・`plan_inspection.py`         | —                                                                                                                                                             |
| 参照の書き直しの対象の範囲           | 使う       | `doc_backend/prepare_index_input.py`             | —                                                                                                                                                             |
| 本文の識別子を宣言へ移し、抜けを補う | 新しく作る | 該当なし                                         | 「migrate」「移行」「satisfies」「補完」「link-requirements」（plugins・.claude）→ 該当なし。REQ-037・REQ-038 の `link-requirements` は要件だけで、実装は無い |

## アプローチ

**選択**: フィーチャースライス。最後に、実際の文書で 1 件ずつ広げる。

**根拠**:

- 利用者が得るものが、通常の運用・移行・重複の解消に分かれていて、それぞれで動作を確かめられる
- 通常の運用を先に作ると、移行のスキルが、できあがった検査をそのまま使える
- `start-implement` は、この計画を実行する道具でもある。途中で作り替えると、読み込み済みの手順と新しい script が食い違い、残りのタスクを準備できない。このため、`start-implement` を変える作業は、executor に任せる最後のタスクにする
- executor は、仕様書を変更できず、使い捨ての script も実行できない。このため、このプロジェクトの仕様書を変える作業（フェーズ 4）と、実際の文書に対する動作の確認は、オーケストレータが行う

## フェーズ

### フェーズ 1: 通常の運用

- **目標**: 設計書に宣言を書き、漏れと見直しを宣言から求められる。宣言で書いた DES-102 と REQ-047 で確かめられる
- **スコープ**: 「対応の書き方の規範」「設計のレビューの観点」「対応の検査」「見直しを示す場面」
- **検証ポイント**: 単体テスト。オーケストレータが、この feature の文書で doc-link を実際に呼んで `report` を実行し、要件漏れの候補が「概要・対象・対象外・未確定事項」だけになることを確かめる

### フェーズ 2: 移行の道具

- **目標**: 移行のスキルが使える
- **スコープ**: 「移行のスキル」「移行の script」
- **検証ポイント**: 単体テスト

### フェーズ 3: 重複の解消

- **目標**: 位置の解決・参照の書き直し・必読の収集を doc-link の結果で行い、forge に文書を解釈する実装が残っていない
- **スコープ**: 「doc-link の呼び出し」「必読の収集と受け渡し」「参照の保守」「forge から無くす実装」
- **検証ポイント**: 全テストと lint。消した名前が、配布物・ルール・案内に残っていないこと

### フェーズ 4: このプロジェクトの移行

- **目標**: 参照の表示名に節番号が残っていない。すべての設計書が移行を終え、`report --all` の `migration_required` と `reviews` が空で、漏れの候補がすべて片づいている
- **スコープ**: 「このプロジェクトの移行」
- **検証ポイント**: 表示名を直した差分を読み、節番号のほかが変わっていないこと。参照の検査で新しい検出が無いこと。設計書 1 件で最後まで試してから、全体へ広げる。`report --all` の結果

フェーズ 4 は、計画書の最後のタスクとして置くが、executor に任せない。仕様書を変更し、利用者の承認を求めながら進めるので、オーケストレータが行う。次のように進める。

- フェーズ 3 までが終わったら、`/forge:start-implement` を続けず、いったん止める。プラグインを読み込み直し、オーケストレータが、フェーズ 4 のタスクを実行中にしてから始める
- 表示名の整理は、使い捨ての script を `.temp/` に置いて行い、終わったら消す。番号を除くと何を指すか分からなくなる表示名は、指し先の見出しの語で補う。リンクのラベル・リンク先・title・見出しと、コードの中は変えない
- 設計書を読んで抜けを補う部分はトークンを多く使うので、始める前に件数と見込みを利用者に示す
- 移行のスキルに不具合が見つかったら、移行を止め、スキルか script を直して、テストを足してから続ける。設計書を手で直して済ませない
- フェーズ 4 が終わるまで、リリースせず、戦略書と計画書を捨てず、旧仕様との統合（`/forge:merge-specs`）も始めない

## リスクと対策

| リスク                                                               | 影響度 | 対策（どのフェーズで潰すか）                                                                                                                                                                          |
| -------------------------------------------------------------------- | ------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| doc-link の結果ファイルの形を取り違える                              | 高     | オーケストレータが、実際に返された結果の形を実装の指示に書いて渡し、テストの入力をその形にする。フェーズ 1 の最終確認で、この feature の文書に対して実際に呼んで確かめる                              |
| 数百件をまとめて宣言へ書く操作は、doc-link 側でも試されていない      | 中     | フェーズ 4 で、1 件で試してから全体へ広げる。誤りが 1 つでもあれば、doc-link はどの文書にも書かない                                                                                                   |
| 移行の途中は、ほかの feature で漏れの検査と計画の作成が止まる        | 中     | フェーズ 4 までを 1 つのブランチで続けて行い、切り替えだけを先に出さない                                                                                                                              |
| `start-implement` を変えたタスクの後に、古い手順のままタスクを続ける | 高     | executor に任せる最後のタスクにする。以後に使うときは、プラグインを読み込み直す。このタスクが失敗したときは、その場の再実行を選ばず、変更を確かめて直接直すか、プラグインを読み込み直してから再開する |
| 表示名を直すと要件の節の内容が変わり、確認の記録が古くなる           | 低     | フェーズ 4 の中で、記録を付けるより前に行う。この feature の文書に、節番号の入った表示名は無い                                                                                                        |
| 配布文書を変えるので、同梱の検索索引が古くなる                       | 低     | 索引の更新は AI を使う。トークンの枠を確かめ、リリースの前に 1 回だけ行う                                                                                                                             |
