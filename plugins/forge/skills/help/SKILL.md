---
name: help
description: |
  forge スキル一覧を表示し、選択したスキルの引数をガイド付きで構成してそのまま実行できる。
  トリガー: "forge help", "forge の使い方", "ヘルプ", "どのスキルを使えばいい"
user-invocable: true
argument-hint: ""
allowed-tools: AskUserQuestion, Skill
---

# /forge:help

このスキルは、forge スキルの案内と、選んだスキルの引数の構成・実行のみを行う。親が依頼している他の作業を引き継いではならない。

forge スキルの使い方をガイドし、そのまま実行できる。

---

## Step 1: スキル選択

以下のリストをテキストで出力してから AskUserQuestion を呼ぶ。**載せるのは利用者が起動できるスキル（frontmatter が `user-invocable: true`）だけである**——起動できないものを選択肢に出すと、選んだ先で止まる:

```
利用可能な forge スキル:

  review                           : コード・文書を別の AI に見せ、所見を確かめて直す
  consult                          : 利用者との対話。分かりやすく伝えて判断を得る。論点ごとに要旨と推奨案
  start-requirements               : 要件定義書の作成。3モード対応
  start-design                     : 設計書の作成。レビュー+自動修正→commit
  start-plan                       : 計画書の作成。レビュー+自動修正→commit
  start-implement                  : 計画書から実装・レビュー・計画更新
  start-uxui-design                : デザイントークン・UI 視覚仕様を創造
  create-requirements-from-plan-mode: plan mode の Markdown plan から要件定義書を作成
  merge-specs                      : 2 つの仕様 DIR（基本 / 追加）の齟齬を内容単位で解消
  migrate-satisfies                : 設計書の本文にある要件の識別子を充足の宣言へ移し、抜けを補う
  onboarding                       : forge の基盤文書を読み、規範ブロックを CLAUDE.md へ転記（承認のうえ）
  query-db-rules                   : プロジェクトのルール文書を検索
  query-db-specs                   : プロジェクトの仕様文書を検索
  update-db-rules                  : ルール文書の索引を更新
  update-db-specs                  : 仕様文書の索引を更新
  setup-doc-structure              : .doc_structure.yaml を対話的に生成
  setup-version-config             : .version-config.yaml を対話的に生成
  update-version                   : バージョンを一括更新。CHANGELOG 自動反映
```

AskUserQuestion:

- question: "スキルを選択してください"
- options: ["review", "start-requirements", "start-design", "start-plan"]
- ※ 他は Other で入力

---

## Step 2: 引数ウィザード

選択されたスキルに応じて、以下の引数ウィザードを実行する。

**対象スキルの `argument-hint` に無い軸を聞かない [MANDATORY]**。ウィザードが集めた答えは Step 3 でコマンドへ組み立てられるため、渡す先の無い軸を聞くと、利用者は答えた内容が効いていると誤解したまま実行する（起動先は黙って無視するか、警告して捨てる）。**各ウィザードを直すときは、まず対象スキルの `argument-hint` を読み、そこにある軸だけを聞く。** 軸の名称も `argument-hint` の意味に合わせる——名前が実際の引数とずれていると、聞き方は残ったまま意味だけが入れ替わる。

### review

#### 2-1. 対象

```
レビュー対象を選択してください:
- まだ commit していない変更
- 今のブランチの変更すべて（ベースのブランチから分かれた後）
- 言葉で指定する（文書・フォルダ・機能など）
```

1 番目は `--diff`、2 番目は `--branch` を組み立てる。2 番目で利用者がベースのブランチを挙げたら、`--branch {ベース}` とする。3 番目は、利用者の言葉をそのまま `--target "{言葉}"` に入れる。

#### 2-2. 修正モード

```
修正モードを選択してください:
- 全件確認して修正（直せる所見のすべてに、採否を聞いてから直す）
- 自動修正（直し方に確信のある所見だけを直し、途中で聞かない。残りは最後に報告する）
```

前者は `--interactive`（既定）、後者は `--auto` を組み立てる。

#### 2-3. 見つけてほしい問題の程度

```
どの程度の問題まで見つけてほしいですか:
- 重要な問題まで（放置すると手戻りや誤解を招くものと、実害が出るもの）
- 致命的な問題だけ（放置すると実害が出るもの）
- 軽微な問題まで
```

2 番目は `--level critical`、3 番目は `--level minor` を組み立てる。1 番目は既定なので、何も付けない。

---

### start-uxui-design

#### 2-1. Feature 名

```
対象の Feature 名を入力してください（省略時はインタラクティブに決定）:
```

#### 2-2. プラットフォーム

```
対象プラットフォームを選択してください:
- ios     : iPhone / iPad アプリのデザイン
- macos   : Mac アプリのデザイン
```

---

### start-requirements

#### 2-1. Feature 名

```
対象の Feature 名を入力してください（省略時はインタラクティブに決定）:
```

#### 2-2. モード

```
作成モードを選択してください:
- interactive          : 対話形式でゼロから要件を固める
- reverse-engineering  : 既存ソースコードから要件を抽出
- from-figma           : Figma デザインから要件を作成（Figma MCP 必須）
```

---

### start-design

#### 2-1. 要件定義書

```
設計する要件定義書のパス・ID・ファイル名を入力してください（省略時は会話の文脈から特定し、分からなければ尋ねます）:
```

入力があれば `--requirement` を組み立てる。

#### 2-2. Feature 名

```
対象の Feature 名を入力してください（省略時は、要件定義書のパスから決めます）:
```

---

### start-plan

#### 2-1. Feature 名

```
対象の Feature 名を入力してください（省略時は specs/ 一覧から選択）:
```

---

### start-implement

#### 2-1. Feature 名

```
対象の Feature 名を入力してください（省略時は対話で確定）:
```

#### 2-2. タスク数

```
今回実行するタスク数を入力してください（省略時は優先度が最も高い 1 件）:
```

入力があれば `-n N` を組み立てる。省略なら `-n` を渡さない。`-n` は優先度順で選択する**タスク数**であり、実行の反復回数ではない（依存せず待たない独立なタスク実行単位だけが並列に実行される）。

---

### create-requirements-from-plan-mode

引数: Markdown plan のファイルパス（省略時は対話で決定）。
入力は Claude Code plan mode が生成した Markdown plan。forge 実装計画書 `{feature}_plan.json`（JSON、`/forge:start-plan` が作成）とは別物。

---

### consult

引数: 対話の対象や問い（省略時は会話の流れから論点を立てる）

---

### merge-specs

引数: `[base] [additional]`（基本 DIR と追加 DIR の 2 つ。短縮名なら `.doc_structure.yaml` の spec ルート配下を自動探索）

---

### migrate-satisfies

引数: `[feature | --all]`（feature を 1 つか、全体。省略時は対話で決定）

---

### setup-doc-structure

引数: なし。実行すると対話的に開始する。

---

### setup-version-config

引数: なし。実行すると対話的に開始する。

---

### update-version

引数: バージョンアップの種別（patch/minor/major/直接指定）。省略時は対話で決定。

---

### onboarding

引数なし。

---

### query-db-rules / query-db-specs

引数: 検索したいタスクの記述。省略時は対話で決定。

---

### update-db-rules / update-db-specs

引数なし。

---

## Step 3: コマンド確認と実行

収集した引数からコマンドを組み立てて表示し、AskUserQuestion を使用して実行確認する:

```
以下のコマンドを実行します:

  /forge:review --branch develop --auto

実行しますか？
- 実行する
- キャンセル
```

「実行する」を選択した場合、対応するスキルを呼び出す。

**frontmatter が `disable-model-invocation: true` のスキル**（`update-version` など）は、スキルを呼び出せない。上の確認は行わず、組み立てたコマンドを示して、利用者自身が実行するよう伝える:

```
以下のコマンドを、ご自身で実行してください（このスキルは、利用者の明示的な起動でだけ動きます）:

  /forge:update-version patch
```
