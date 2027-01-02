# Changelog

All notable changes to this project will be documented in this file.

## [forge 0.3.1] - 2027-01-03

### forge

- **変更**: 要件と設計の対応を、設計書の本文に書いた識別子ではなく、充足の宣言（設計の節が満たす要件の節を並べた、表示されない記述）で持つ。`/forge:start-design` が設計を書く時点で記録する。doc-link の充足の宣言の機能が要る（0.4.1 で確認）（#55）。
- **変更**: 本文に要件の識別子を書いた設計書が残っていると、漏れの検査と計画の作成が止まる。`/forge:migrate-satisfies` で移す。
- **変更**: `/forge:start-plan` は、要件が変わって見直していない設計があると、見直しが終わるまで計画を作らない。
- **変更**: `/forge:review` の `--level` の既定を、致命的な問題だけから、重要な問題までに変えた。致命的なものだけでよいときは `--level critical` を指定する。
- **変更**: `/forge:review` は、`--interactive` と `--auto` の同時指定を受け付けない。
- **feat**: 既存の設計書を充足の宣言へ移し、対応の抜けを補う `/forge:migrate-satisfies` を追加した。
- **feat**: `/forge:update-db-specs` が、要件が変わって見直しが要る設計を、最後に示す。
- **feat**: `/forge:update-db-links` が、移動した文書への古いリンク先も直す（#48）。
- **fix**: `/forge:start-plan` が、タスクグループの完了時に検査が通るかと、executor に任せられるかを確かめずに計画を作る不具合を直した。
- **fix**: `/forge:consult` が、複数の項目を統合して示すときに、統合したことと理由を示すようにした。
- **refactor**: 見出し・リンク・識別子の解釈と、参照の書き直しを doc-link に任せ、重複していた実装と内部用のスキル `resolve-db-ids` を廃止した。

## [marketplace 0.3.1] - 2027-01-03

### marketplace

- **chore**: forge 0.3.1 のリリースに伴い marketplace バージョンをバンプ

## [forge 0.3.0] - 2027-01-02

### forge

- **変更**: `/forge:review` を作り直した。対象を分割して毎回レビュアーを起動する方式をやめ、文脈を保って続けて使う 1 つのレビュアー（Claude Code か Codex の別の会話）に頼む。再レビューと次のレビューで、同じ会話を続けて使う。
- **変更**: `/forge:review` の対象の `--files`・`--dirs` を廃止した。`--target "言葉"` で指定する。対象を省略すると、未 commit の変更、無ければブランチの変更すべてになり、確認を待たずに始まる。
- **変更**: `/forge:review --branch` は、ベースのブランチを `--branch develop` のように指定できる。省略すると、`develop`・`main` などのうち、いちばん近くで分かれたものになる。
- **変更**: `/forge:review --auto` は、途中で一度も聞かない。直し方に確信のある所見だけを直し、残りは最後に報告する。
- **変更**: `/forge:review` のレビュアーの指定から `agent-review` を廃止した。`.claude/.forge.yaml` に指定が残っていると、直し方を示して止まる。`claude` か `codex` に書き換える。
- **feat**: `/forge:review --level` で、どの程度の問題まで見つけてほしいか（致命的・重要・軽微）を選べる。
- **feat**: `/forge:start-plan` は、計画書を書く前に、タスクの分け方と、起動する executor の数の見込みを示して承認を得る（#51）。
- **fix**: `/forge:start-implement` が、レビューの前に中断すると再開できない不具合と、途中のタスクグループがレビューから漏れる不具合を直した。
- **fix**: `/forge:start-implement` の executor が、タスクの求めるファイルを削除できるようにした。
- **fix**: `/forge:update-db-links` が、同じ文書の中を指すリンクにも title を書けるようにした。
- **fix**: `/forge:merge-specs` の手順どおりに進めると、消した文書へのリンクが残る不具合を直した。
- **fix**: 規範の文書と手順書の食い違いを直した。

## [marketplace 0.3.0] - 2027-01-02

### marketplace

- **chore**: forge 0.3.0 のリリースに伴い marketplace バージョンをバンプ

## [forge 0.2.2] - 2026-12-30

### forge

- **変更**: `/forge:query-db-rules` と `/forge:query-db-specs` は、結果をパスではなく、文書検索の識別子（DLID。文書とセクション）と関連の強さで返す。文書を読むときは、識別子を `/forge:resolve-db-ids` に渡して場所を得る。
- **変更**: 要件定義書・設計書は 1 つの文書に書くのを基本とし、基本と詳細に分けることを必須にしない。
- **refactor**: レビューの参照用の文書を、パスではなくセクション単位で受け渡す。参照の量が基準を超えて、大きな対象をレビューできないことを減らす。
- **refactor**: 別のコンテキストで作られた成果物は、受け取った親がレビューする。実装後のレビューと ADR のレビューに適用する。
- **refactor**: `/forge:start-plan` の実装戦略は、専用の Agent に任せず、スキルの実行主体が策定する。Agent `plan-strategist` を廃止した。
- **fix**: 利用者のファイルを書き換える script が、CRLF の改行を LF に変えないようにした（#47）。
- **fix**: 計画と実装を現行の実装から組み立てる定めを足し、既存機能の作り直しを防ぐ（#50）。
- **fix**: 計画書の規則が、目的の同じ作業を細かいタスクに分けさせる不具合を直した（#51）。

## [marketplace 0.2.2] - 2026-12-30

### marketplace

- **chore**: forge 0.2.2 のリリースに伴い marketplace バージョンをバンプ

## [forge 0.2.1] - 2026-12-24

### forge

- **変更**: 旧版の doc-link を使っていたプロジェクトは、管理状態（`.doc-link/`）の移行が必要である。`/doc-link:migrate` を実行する。
- **変更**: 要件定義書の、要件 ID の接頭辞（`FNC-` 等）による項目 ID と見出しの前置きを廃止した。節は文書検索の識別子（DLID）で指す。
- **変更**: 計画の検査は、タスクグループの最終メンバー以外に `build_check: on_group_complete` を指定した計画を拒否する（#23）。
- **feat**: 文書の管理規範（文書の ID と DLID、参照の張り方）を追加した。
- **feat**: レビューは、当たる規定が無くても、対象に実在する問題を所見として扱う（#36）。
- **fix**: レビューの規範・観点文書・SKILL・script の食い違いを直した。参照先が実在するかはレビュー観点から外し、索引の更新の参照検査が担う（#36、#37）。
- **fix**: doc-link の新しい管理状態の配置と返り値（`excluded`・`scope_changed`）に対応した。
- **fix**: 見出しの行末の識別子を、HTML コメントの形でも読む。読めないと、要件と設計の対応が 0 件になっていた（#40）。
- **fix**: 索引が一度も作られていないプロジェクトで、要件定義書の作成などが識別子の発行で止まらないようにした（#39）。
- **fix**: ADR の依頼の公開に失敗したとき、入力ファイルを残し、同じ入力で再実行できるようにした（#16）。

## [marketplace 0.2.1] - 2026-12-24

### marketplace

- **chore**: forge 0.2.1 のリリースに伴い marketplace バージョンをバンプ

## [forge 0.2.0] - 2026-12-14

### forge

- **feat**: レビュー対象を単位に分けて並行にレビュー・評価し、全単位の結果を統合する。各単位は reviewer の完了後に独立した evaluator が検証する。
- **feat**: 要件・設計・計画の対応を節の DLID でたどり、対応漏れを検出する。設計書は実現する要件の節を直書きで示し、計画書の各タスクは `design_section_ids` で実現する設計の節を指す。
- **変更**: `design_section_ids` のない旧形式の計画書は、そのまま実装を再開できない。`/forge:start-plan` の更新モードで現行形式に直してから `/forge:start-implement` を実行する。
- **fix**: reviewer の所見一覧を全件検証し、正常終了と一括公開する。未提出や不正な入力を「指摘なし」として扱わない（#25）。
- **fix**: 結果ファイルがない、または未封緘の場合に、Agent が終了したと断定しない。完了は通知の総数ではなく、ラウンド・単位・担当ごとに照合する。実行状態の自動判定は未対応（#27）。
- **fix**: 文書参照を必要な箇所に絞り、欠けていたリンクを補った。索引更新では参照の title とアンカーを索引構築前に整える。文書検索の空入力や、実装開始時に解決できない計画書の識別子も明示的に拒否する。

## [marketplace 0.2.0] - 2026-12-14

### marketplace

- **chore**: forge 0.2.0 のリリースに伴い marketplace バージョンをバンプ

## [forge 0.1.7] - 2026-12-04

### forge

- **fix**: レビューの比例性の原則（投機的な防御の抑止）の例外が、データ損失・セキュリティ・破壊的操作を、発生しにくさや戻せるかを問わず必ず修正する所見にしていた。故障の注入や複数の異常の同時発生でしか起きない競合まで高い重大度の所見になり、修正で変更の範囲が膨らんでいた。例外を、重篤である・通常の運用で起きる経路を示せる・利用者の再実行や履歴で戻せない、の 3 条件をすべて満たすものに絞った。条件を満たさないものは投機的な防御として扱い、判定できないときは `skip` または `create_issue` にする。対策が小さく、分岐も検証できない経路も増やさないなら採用してよいことも、3 点チェックに加えた
- **refactor**: 同じ例外の条文を持っていた reviewer・evaluator・レビュー優先度規約の記述を、比例性の原則の正本への参照にした。「迷ったら所見にする」の記述を除いた
- **chore**: rules の索引と同梱の検索インデックスを再構築し、参照元のリンクの title の内容ハッシュを更新した

## [marketplace 0.1.7] - 2026-12-04

### marketplace

- **chore**: forge 0.1.7 のリリースに伴い marketplace バージョンをバンプ

## [forge 0.1.6] - 2026-12-02

### forge

- **fix**: `update-db-rules` / `update-db-specs` が、doc-link が利用者に確認できない文脈のために確認の質問を返して終えたとき、成功として扱わず、質問と選択肢をそのまま呼び出し元へ返すようにした。これまでは、索引を更新していないのに、更新したと報告しうる状態だった。要件 REQ-014・設計 DES-057 と、検査（lint）に反映した
- **fix**: `scope` を持たない target は `/forge:update-version` に自動検出されず、「変更されたプラグインがありません」と表示されていた (#17)。`get_version_status.py` が `scope_defined` と `summary.scope_missing` を出し、`update-version` が、`scope` が無いために検査していない target と対処を伝える。`setup-version-config` が `scope` の候補を示して確認する（「scope なし」も選べる。再実行時は、既存の target に `scope` の追加を確認する）。設計 DES-023 とガイドに `scope` と `exclude` を記載した
- **chore**: rules の索引を、文書のリンクの title に合わせて再構築した

## [marketplace 0.1.6] - 2026-12-02

### marketplace

- **chore**: forge 0.1.6 のリリースに伴い marketplace バージョンをバンプ

## [forge 0.1.5] - 2026-11-30

### forge

- **feat**: 文書検索 wrapper（`query-db-rules` / `query-db-specs` / `update-db-rules` / `update-db-specs`）を doc-link の 1 本にした。検索基盤（doc-db か ToC）の選択は doc-link が持つ。forge が持っていた、doc-db との直接通信・backend の順序と優先指定（`.claude/.forge.yaml` の `doc_backend`。残っていても無視される）・`update-db-*` の `--backend` 引数を廃止した
- **docs**: 検索で取りこぼしを出さないために、検索基盤を ToC に固定する手順（`/doc-link:config-backend --backend toc`）を、導入の案内（`docs/readme/setup-doc-link`）に加えた。レビュー実行主体の切り替えの案内は `docs/readme/review-backend` に分けた。要件 REQ-014・設計 DES-057 を doc-link 一本の内容に書き直し、決定の記録 ADR-093 を加えた
- **docs**: 文書への参照（ID・ファイル名・パス）はリファレンスリンクで書くことをルール化し（文書スタイル指針・レビュー観点の重大度カタログ・用語集の書式）、doc-link 0.2.0 の管理状態へ更新した

## [marketplace 0.1.5] - 2026-11-30

### marketplace

- **chore**: forge 0.1.5 のリリースに伴い marketplace バージョンをバンプ

## [forge 0.1.4] - 2026-11-26

### forge

- **feat**: 文章の意味を判定モデルに問う AI-Linter（`ai_lint/`）を加え、検索系 SKILL の文言検査を置き換えた (#14)
- **fix**: 継承型 SKILL の引数の扱いを要件に足し、検索系 SKILL の出力の記述の重複と矛盾を直した。引数の扱いの記述は、汎用の作成ガイドから forge の作成方針へ移した (#14)
- **fix**: `update-db-specs` が、文書の無い置き場を問題として報告しないようにした。あわせて仕様文書の記述の不具合 3 件を直した
- **fix**: forge 内蔵の検索索引を生成する script が、doc-link 0.1.6 以降の索引の形式（`documents` が文書 ID の文字列）を読めない不具合を直し、テストを追加した
- **refactor**: 文面だけを見る静的な検査を `tests/` から `lint/` へ移し、CI の別ゲートにした (#8)
- **docs**: forge 内蔵ドキュメント検索の要件定義書（REQ-035）・設計書（DES-090）・ADR-091 を加えた。doc-link の索引の名前の呼び名を、doc-link の用語「ToC 識別キー」に揃えた (#14)
- **chore**: doc-link の最新の形式に合わせて索引を再構築し、参照の記録を移行した。`dprint.jsonc` の整形対象外を見直した (#14)

## [marketplace 0.1.4] - 2026-11-26

### marketplace

- **chore**: forge 0.1.4 のリリースに伴い marketplace バージョンをバンプ

## [forge 0.1.3] - 2026-11-20

### forge

- **feat**: エラー分類の規範を、文書を作る工程・レビュー観点・CLAUDE.md へ行き渡らせた
- **fix**: 文書検索 backend を doc-link へ差し替え、backend の参照を wrapper に集約した。forge 内蔵文書の検索索引も doc-link へ移した
- **fix**: 文書検索 wrapper の仕様をレビューし、要件・設計・SKILL の食い違いを直した
- **fix**: コンテキスト収集の文書検索を Agent に委ねず直接実行し、失敗したら後続へ進まないようにした (#11)
- **fix**: 見出しの行末の DLID で壊れた ADR の構成検査と DES-085 のアンカーを直した
- **fix**: 文書への参照をリファレンスリンクで書く規範に改め、既存のリンクを書き換えた

## [marketplace 0.1.3] - 2026-11-20

### marketplace

- **chore**: forge 0.1.3 のリリースに伴い marketplace バージョンをバンプ

## [forge 0.1.2] - 2026-11-17

### forge

- **feat**: 用語の命名原則・`[用語]` 表記・用語集（glossary）を加えた
- **fix**: `find_doc` が空の名前で全件に当たる退行を直し、ID の後ろの区切りに依存せず、番号の終端まで照合して文書を探すようにした
- **fix**: `next-spec-id` が specs の置き場を `doc-structure` スキルで求めるようにした。置き場の宣言が無い・不正なときは、`specs/` を推測せずエラーで報告する
- **fix**: forge 同梱 ToC の checksums を、doc-advisor の出力のコピーにした
- **refactor**: 他のスキルへの窓口を SKILL だけにした（`doc-structure`・`next-spec-id`・`uxui_analysis_workflow` の置き場の解決）。テストがリポジトリのルートを `tests` の `REPO_ROOT` から得るようにし、文言を固定するテストを削除した
- **docs**: 共通 script は直接使ってよく、禁止されるのは他のスキルの script の直接呼び出しだけであると規約に明記した。agent は自分を起動したスキルの script を直接呼んでよい旨も加えた
- **docs**: 設計文書の置き場の解決手段を `/forge:doc-structure` とし、`doc_structure` の宣言を必須とする記述を取り除いた。glossary を `setup-doc-structure` の既定に含め、`doc_structure_format` の引数の記述を実装に合わせた
- **docs**: dprint 設定ファイル名の記述を `dprint.jsonc` に揃え、CI の dprint を 0.64.3 へ上げた。文書スタイル指針や実装ガイドラインの語・タグを整えた
- **chore**: dprint 設定を `dprint.jsonc` へ移行し、CLAUDE.md を更新し、検索インデックスを再生成した

## [marketplace 0.1.2] - 2026-11-17

### marketplace

- **chore**: forge 0.1.2 のリリースに伴い marketplace バージョンをバンプ

## [forge 0.1.1] - 2026-10-27

### forge

- **feat**: `create-requirements-from-plan-mode` が `plansDirectory` 設定を読むようにした
- **fix**: SKILL と agent の記述の誤りを直し、`.env` を `.gitignore` に加えた
- **docs**: ルール文書を、配布先へ写す汎用のもの（`plugin_`）と forge 固有のもの（`forge_`）に分け、参照を更新した。uv 利用ルールを加え、公開直後の版を取り込まない設定の宣言先を ADR-089 に記録した
- **docs**: 比例性の原則に、極めてまれで起きても収まる障害への対策は害になる旨を加え、reviewer / evaluator の判定にも反映した。外部依存と公式仕様の確かめ方の記述を、規範の正本どおりに直した
- **chore**: CLAUDE.md と DEVELOPMENT.md を整理し、検索インデックスを再生成した

## [marketplace 0.1.1] - 2026-10-27

### marketplace

- **chore**: forge 0.1.1 のリリースに伴い marketplace バージョンをバンプ

## [marketplace 0.1.0] - 2026-10-23

### marketplace

- **chore**: マーケットプレイス名を `sdd-forge` に改め、版を 0.1.0 から数え直す（旧 `bw-cc-plugins` からの移管）。作者表記を `k2moons` に統一した
- **chore**: 全スキルの冒頭に責務宣言をそろえ、ADR-089 に決定を記録した
- **fix**: `update-version` を利用者の明示的な起動に限り、`help` はコマンドの表示にした
- **fix**: CI を `unittest` と `dprint check` の実体に直し、dprint に TOML プラグインを追加した
- **chore**: 一時ファイルの置き場を `.temp/<plugin>/<skill>/` に統一し、`mktemp` を廃止した
- **chore**: 文書の履歴記述と、旧物の不在を検査するだけのテストを整理し、変更行 gate 一式を削除した。実装ガイドラインと script のエラー出力の規範を新版にした
