---
name: start-requirements
description: |
  要件定義書を作成する。3モード対応: 対話形式でゼロから/既存コード解析で逆算/Figma デザインから抽出。
  完了後にレビュー+自動修正→ToC更新→commit の完了フローを実行する。
  トリガー: "要件定義", "要件定義書作成", "ソースから要件抽出", "Figma から要件"
user-invocable: true
argument-hint: "[feature-name] [--mode interactive|reverse-engineering|from-figma]"
allowed-tools: Skill, Read, Bash
---

# /forge:start-requirements

このスキルは、要件定義書を作成する処理（完了後のレビュー・ToC 更新・commit を含む）のみを行う。親が依頼している他の作業を引き継いではならない。

要件定義書を作成する。3つのモードに対応:

- **interactive**: ゼロから対話しながら要件を固める
- **reverse-engineering**: 既存アプリのソースコードから要件を抽出
- **from-figma**: Figma デザインファイルから要件とデザイントークンを作成

## Goal

選択モード（interactive / reverse-engineering / from-figma）に応じて要件定義書を作成し、レビュー+自動修正・ToC更新・commit まで完走すること。

## フロー継続

Phase 完了後は立ち止まらず次の Phase に自動で進む。不明点がある場合のみ AskUserQuestion で確認する。

## 対話の基本原則

利用者との対話は、Skill ツールで `/forge:consult` を起動し、その**新規作成**の手順で進める（論点の提示・推奨案・
決着を求めない進め方・叩き台を書いたら止まること）。要件定義に固有の原則は `requirements_interactive_workflow.md`
§ 対話の基本原則にある。

要点のみ:

- 改訂履歴セクションを作らない (履歴は CHANGELOG.md、設計判断の変更は ADR へ)
- 大規模 rewrite 後は grep で stale 文言を必ず検査
- システム的 feature は「用語 → アーキテクチャ → 状態 → データモデル → 要件」の順で積み上げる
- 「批判的にレビュー」依頼には A/B/C 比較 + 1 推奨案 + 決定は委ねる、のフォーマットで返す

## コマンド構文

```
/forge:start-requirements [feature] [--mode interactive|reverse-engineering|from-figma]
```

| 引数    | 内容                                                   |
| ------- | ------------------------------------------------------ |
| feature | Feature 名（省略時は、要件定義書を書く直前に確定する） |
| --mode  | モード指定（省略時は選択肢提示）                       |

新規か既存への追加か、差分開発かどうかは引数で指定しない。差分開発かどうかは、interactive のときだけ、既存の要件定義書との関係から判定する（下記「要件定義書を書く直前の決定」）。

---

## 前提確認

### Step 1: モード選択

`--mode` 未指定時、AskUserQuestion を使用して選択肢を提示する:

```
どの方法で要件定義を開始しますか？
1. interactive         — ゼロから対話しながら要件を固める
2. reverse-engineering — 既存アプリのソースコードを解析して要件を抽出
3. from-figma          — Figma デザインファイルから要件とデザイントークンを作成
```

---

## Phase 0: 事前確認（全モード共通）

**フィーチャー概念の把握**: 以下を Read し、フィーチャーとは何か・名前空間の原則を把握する。

- `${CLAUDE_PLUGIN_ROOT}/docs/additive_development_spec.md` §0 — フィーチャーの概念定義

feature・出力先・ファイル名は、ここでは決めない。要件定義書のファイルを書く直前に、次の「要件定義書を書く直前の決定」で決める。ファイル名の `{name}` は、書く内容が固まってからでないと決められないためである。

---

## 要件定義書を書く直前の決定（全モード共通）

各ワークフローは、要件定義書のファイルを書く直前（文書 ID の採番の直前）に、次の順で決める。決定を行う位置は、各ワークフローが指定する。

### 1. 完全新規かどうか

`Skill` ツールで `doc-structure` を、`args` を `dir-of doc_type=requirement` として呼び（feature を指定しない）、既存の要件定義書の有無を、返された `has_existing` で求める。既存の要件定義書が 1 件も無ければ完全新規である（`additive_development_spec.md` §0）。interactive は、既存資産の確認の要否を決めるために、この判定を Phase 0 で先に行い、結果を使う。

### 2. 差分開発かどうかの判定（interactive のみ）

完全新規でない場合、interactive は、純粋追加型か差分開発型かを判定し、ユーザーの承認を得る。手順は `requirements_interactive_workflow.md` が定める。reverse-engineering と from-figma は、既存のコード・Figma から要件を起こすため、判定しない。

### 3. feature の決定

`Skill` ツールで `doc-structure` を、`args` を `decide-feature doc_type=requirement` として呼んで決める。引数で feature が指定されていれば `feature={feature}` も渡す（変更せずそのまま使用。AI による置き換え禁止）。`decision` の扱いは `doc-structure` の `decide-feature` の契約に従う（決められなければ `ask` が返るので、AskUserQuestion でフィーチャー名を確認する）。

差分開発型のときは、旧仕様と分離して管理するため、差分 feature を使う（`additive_development_spec.md` §0）。決定した feature が既存の feature を指す場合は、AskUserQuestion で確認する。

### 4. 出力先ディレクトリの解決

`Skill` ツールで `doc-structure` を、`args` を `dir-of doc_type=requirement feature={feature}` として呼び、出力先ディレクトリを求める。

宣言が無い・エントリが無い場合の扱いは `doc-structure` が担う（本スキルは既定パスを持たない）。

### 5. ファイル名の決定

ファイル名は `{文書 ID}_{name}_spec.md`（例: `REQ-001_login_screen_spec.md`）とする。文書 ID は、各ワークフローの採番手順で取る。

`{name}` は英語のスネークケースで、**その要件が扱う機能を表す名前**とする。一覧を見た人が中身を推測できること。`spec` / `detail` 等、内容を示さない名前を使わない。

### 6. 見出しの識別子

書く前に、新しく書く見出しの数（新しい文書なら frontmatter の文書 ID の分を足す）を数え、Skill ツールで `/doc-link:issue-dlid` を、その数を引数に 1 回呼ぶ。返った識別子を、見出しの行末と frontmatter の `doc_link_id` に 1 つずつ書く。見出しには番号や項目の ID の前置きを付けない（`${CLAUDE_PLUGIN_ROOT}/docs/document_style_guide.md`「見出しの書き方」）。索引が一度も作られていないことを理由に発行が失敗したときは、Skill ツールで `/forge:update-db-specs` を引数なしで起動してから、発行を 1 回だけやり直す。それ以外の理由で失敗したとき、または索引の更新かやり直しが失敗したときは、識別子を自分で作らず、エラーを利用者へ報告して止まる。

---

## 用語集を書く（全モード共通）

各ワークフローは、用語集に語を書く位置で、本節に従う。用語の命名と本文での表記は `${CLAUDE_PLUGIN_ROOT}/docs/document_style_guide.md` §9 が、用語集の 2 層（プロジェクトと feature）・振り分け・構造・ID・ファイル名は `${CLAUDE_PLUGIN_ROOT}/docs/glossary_format.md` が定める。

1. **語を振り分ける**: 特有の意味を持つ語があるときだけ行う。`glossary_format.md`「用語の振り分け」に従い、語ごとに、プロジェクトの用語集か feature の用語集かを決める。どちらかの用語集に既にある語は、加えず、そのまま使う
2. **置き場**: `Skill` ツールで `doc-structure` を呼ぶ。プロジェクトの用語集は `args` を `dir-of doc_type=glossary` として（feature を渡さない）、feature の用語集は `dir-of doc_type=glossary feature={feature}` として呼ぶ。feature の用語集の結果の `feature_applied` が `false` なら、feature の置き場が無いので、その語もプロジェクトの用語集に置く。宣言が無い・エントリが無い場合の扱いは `doc-structure` が担う
3. **加えるか作るか**: 置き場に用語集のファイルが既にあれば、そのファイルに語を加える。無ければ新しく作る。加える語が無い用語集は作らない（空の用語集を作らない）
4. **ID とファイル名**（新しく作るとき）: `glossary_format.md`「配置と ID」に従う。採番は、`next-spec-id` スキルで行う（各ワークフローの文書 ID の採番と同じ）
5. **要件定義書との対応**: 要件定義書は、冒頭に、使う用語集の行を書き（同「文書冒頭の用語集の行」）、本文では用語を `[用語]` と書く（`document_style_guide.md` §9.3）
6. **見出しの識別子**: 新しく作る用語集と、既にある用語集に新しく書く見出しには、要件定義書と同じく、「要件定義書を書く直前の決定」の 6 に従って識別子を得て付ける

---

## ワークフローの実行

モード確定後、該当するワークフローファイルを **Read** し、そのファイルの指示に従って作業を実行する。

| モード              | ファイルパス                                                                                        |
| ------------------- | --------------------------------------------------------------------------------------------------- |
| interactive         | `${CLAUDE_PLUGIN_ROOT}/skills/start-requirements/docs/requirements_interactive_workflow.md`         |
| reverse-engineering | `${CLAUDE_PLUGIN_ROOT}/skills/start-requirements/docs/requirements_reverse_engineering_workflow.md` |
| from-figma          | `${CLAUDE_PLUGIN_ROOT}/skills/start-requirements/docs/requirements_from_figma_workflow.md`          |

Read 後、ワークフローファイルの最初の Phase から開始する。各ワークフローは完了処理（AI レビュー・ToC 更新・commit 確認）まで自己完結している。SKILL.md に戻る必要はない。
