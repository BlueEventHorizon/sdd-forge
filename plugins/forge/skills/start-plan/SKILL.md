---
name: start-plan
description: |
  設計書から実装戦略を策定し、タスクを抽出して計画書を作成・更新する。レビュー+自動修正→commit まで一貫実行。
  トリガー: "計画書作成", "計画開始", "start plan", "start planning"
user-invocable: true
argument-hint: "[feature]"
allowed-tools: Bash, Read, Write, Edit, Glob, Grep, Agent, Skill, AskUserQuestion
---

# /forge:start-plan

このスキルは、設計書から計画書を作成・更新する処理（レビュー・commit を含む）のみを行う。親が依頼している他の作業を引き継いではならない。

設計書から実装戦略を策定し、タスクを抽出して計画書を作成または更新する。

## Goal

設計書からタスク抽出・計画書作成・レビュー+自動修正・commit まで完走すること。

## フロー継続

Phase 完了後は立ち止まらず次の Phase に自動で進む。不明点がある場合のみ AskUserQuestion で確認する。

---

## コマンド構文

```
/forge:start-plan [feature]
```

| 引数    | 内容                             |
| ------- | -------------------------------- |
| feature | Feature 名（省略時は対話で確定） |

追加開発かどうかは引数で指定しない。入力の設計書・要件定義書の一時マーカーで判定する（Phase 2.2）。

---

## 事前準備

### Feature の確定

対象 Feature を確定する。Feature が決まらないと、入力（どの設計書から計画するか）も出力先も決まらない。

**フィーチャー概念の把握**: 以下を Read し、フィーチャーとは何か・名前空間の原則を把握する。

- `${CLAUDE_PLUGIN_ROOT}/docs/additive_development_spec.md` §0 — フィーチャーの概念定義

`Skill` ツールで `doc-structure` を、`args` を `decide-feature doc_type=plan` として呼んで決める。
引数で feature が渡されていれば `feature={feature}` も渡す（変更せずそのまま使用。AI による置き換え禁止）。
`decision` の扱いは `doc-structure` の `decide-feature` の契約に従う（決められなければ `ask` が返るので、AskUserQuestion で対象 Feature を確認する）。

### 出力先の解決

計画書の出力先を特定する。入力文書（設計書）は Phase 1 で検索して特定する。

`Skill` ツールで `doc-structure` を、`args` を `dir-of doc_type=plan feature={feature}` として呼び、出力先ディレクトリを求める。

宣言が無い・エントリが無い場合の扱いは `doc-structure` が担う（本スキルは既定パスを持たず、出力先を独自に尋ねない）。

### モード判定

出力先の計画書の存在を確認し、モードを決定する。

| 状況               | モード                           |
| ------------------ | -------------------------------- |
| 計画書が存在しない | **新規作成モード** → 次の節へ    |
| 計画書が存在する   | AskUserQuestion でユーザーに確認 |

既存計画書がある場合、AskUserQuestion を使用して確認する:

- 既存計画書を更新する → 既存計画書を Read して現状を把握し、次の節へ
- レビューのみ行う → Skill ツールで `/forge:review --files {既存計画書パス}` を起動して終了

### プラグイン文書の読み込み

以下のプラグイン文書を**常に**読み込む:

- **`${CLAUDE_PLUGIN_ROOT}/docs/plan_principles_spec.md`** — 計画書作成原則・タスク設計ガイドライン（計画書ファイルの形式そのものは script が保証するため、AI が読む必要はない）
- **`${CLAUDE_PLUGIN_ROOT}/docs/strategy_principles_spec.md`** — 実装戦略書の定義と原則（計画書との線引き・差分開発の扱いを含む）
- **`${CLAUDE_PLUGIN_ROOT}/docs/document_style_guide.md`** — 文書スタイル指針（タグ・見出し・参照記法・用語）
- **`${CLAUDE_PLUGIN_ROOT}/docs/document_management_spec.md`** — 文書の管理規範（識別・参照・連鎖・発見）

---

## Phase 1: コンテキスト収集

以下の 2 つの検索を、Skill ツールで順に起動する。検索を別の Agent に委ねない（索引の更新の確認など、検索の途中で利用者への確認が要ることがあり、Agent の中からは確認を出せない）。

**検索が失敗した場合、または検索が行われなかった場合**（索引が未整備で、整備が見送られたとき。検索スキルは失敗として返さない）: 後続の Phase へ進まず、その内容を利用者に報告して指示を待つ。0 件は失敗ではなく、正しい結果である。

### 1.1 要件定義書・設計書の収集

`/forge:query-db-specs {feature}` を起動し、計画書の作成に必要な要件定義書と設計書（`*_design.md`）を特定する。

### 1.2 計画書ルールの収集

`/forge:query-db-rules {feature} 計画` を起動し、計画書の作成に適用するフォーマット・タスク設計ルールを特定する。

### 1.3 収集結果の確認

2 つの検索結果をそのままユーザーに表示する。5 件以下は全件表示、6 件以上は先頭 3 件 + `... 他 N 件`。

---

## Phase 2: 文書の読み込み

### 2.1 収集済み文書の読み込み

Phase 1 の 2 つの検索結果を起点に、必要なファイルを Read する:

- **仕様書の検索結果** → 設計書 (`*_design.md`) と要件定義書を Read
- **計画書ルールの検索結果** → プロジェクト固有の計画書フォーマット・タスク設計ルールを把握（プラグイン文書より優先）

**仕様書の検索結果に設計書が含まれていない場合** → 設計書は実装戦略の前提であり欠かせないため、AskUserQuestion で設計書のパスを手動で指定してもらう。指定できなければ中止する。

要件定義書は任意である。要件定義書を持たないプロジェクトがあるため、見つからなくてもそのまま進む。

### 2.2 追加開発かどうかの判定

2.1 で読んだ設計書と要件定義書（あれば）が、差分 feature の一時マーカー（`feature_type: temporary-feature`）を持つかを、次の script で判定する。引数では指定しない。

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/doc_structure/feature_marker.py" --paths {設計書・要件定義書のパス}...
```

- **終了コード 0**: JSON の `any_marker` が `true` なら追加開発、`false` なら追加開発ではない
- **終了コード 1**: 判定できない文書がある。JSON の `errors` をそのままユーザーに伝え、AskUserQuestion で確認する。推測で「追加開発ではない」としない

追加開発のときは、以下を Read し、判定基準・旧仕様の置き換え・merge 手順を把握したうえで Phase 3 に進む:

- `${CLAUDE_PLUGIN_ROOT}/docs/additive_development_spec.md` — 追加開発ワークフロー仕様（§1 適用条件・対象外）
- `${CLAUDE_PLUGIN_ROOT}/docs/frontmatter_format.md` — frontmatter 定義一覧

### 2.3 関連する既存の仕様書の検索

2.1 で読んだ設計書をもとに、Skill ツールで `/forge:query-db-specs` を起動し、この feature に関係する**既存の**要件定義書・設計書を検索する。Phase 1 の検索は当該 feature の文書を特定するものであり、既存の仕様は含まれない。実装戦略の策定（Phase 3）は Agent が行い、Agent の中からは検索できないため、ここで検索して依頼に載せる。

- 追加開発では、**旧仕様（この feature が置き換える範囲の既存の要件定義書・設計書）** を必ず探す
- 追加開発かどうかを問わず、この feature が依存する・接続する他の機能の仕様を探す

検索結果から、2.1 で読んだ当該 feature の文書を除いたものが、関連する既存の仕様書である。失敗したとき・検索が行われなかったときの扱いは Phase 1 と同じである。

---

## Phase 3: 実装戦略の策定

タスク分割の前に、設計書全体を俯瞰し「どういうアプローチで実装に到達するか」をカスタム Agent `forge:plan-strategist` に策定させる。

**Agent との間で運ぶのは識別値（`output_dir` と `feature`）だけである。** 依頼の中身も戦略書の本文も prompt / return value に載せない。依頼は script が組み立てて置き、戦略書は Agent が直接書き、成否は script が終了の値で判定する。

```bash
SCRIPT="${CLAUDE_PLUGIN_ROOT}/scripts/plan/strategy_exchange.py"
```

### 3.1 依頼を置く

Phase 2 で読んだ設計書パス・要件定義書パス（あれば）、計画書ルールの検索結果のルール文書パス、2.3 で得た関連する既存の仕様書のパスを script に渡して依頼を置く。パスは 1 件ごとにオプションを繰り返す:

```bash
python3 "$SCRIPT" open --output-dir "{output_dir}" --feature "{feature}" \
  --design-doc "{設計書パス1}" [--design-doc ...] \
  [--requirement-doc "{要件定義書パス1}" ...] \
  [--rules-doc "{ルール文書パス1}" ...] \
  [--related-spec-doc "{関連する既存の仕様書パス1}" ...]
```

`open` が失敗した場合（終了コードが 0 以外）は、標準出力の `errors` を利用者へ報告して止める。終了コードが 2（引数を受理できない）のときは標準出力が空なので、標準エラーの内容を報告する。

既存戦略書（`{output_dir}/{feature}_strategy.md`）の有無は script が判定して依頼に入れる。特定の生成元を問わず、このパスに実装戦略書が既にあれば、設計フェーズ中の議論・レビュー往復で判明した移行方針・フェーズ分割が記録されている可能性があり、Agent はそれを土台にする。

### 3.2 カスタム Agent の起動

Agent ツールで `forge:plan-strategist`（`${CLAUDE_PLUGIN_ROOT}/agents/plan-strategist.md`）を起動する。prompt に書くのは識別値だけである:

```
Agent ツール起動: 実装戦略策定 (subagent_type: forge:plan-strategist)
prompt:
  - output_dir: {output_dir}
  - feature: {feature}
```

必読文書、依頼の読み方、関連する既存の仕様書と既存コードを読む手順、書いてよいのは戦略書だけという制約は agent 定義が持つ。**prompt で指示を重ねない。**

### 3.3 成否の判定

Agent の完了後、script で成否を判定する。return value の内容で判断しない:

```bash
python3 "$SCRIPT" check --output-dir "{output_dir}" --feature "{feature}"
```

- `status: ok` → 3.4 へ
- `status: error` → Agent が策定を終えられなかった。Agent の return value（何が起きたかの自然文）を添えて利用者へ報告し、AskUserQuestion で再実行か中止かを確認する。**再実行は 3.1 からやり直す**（`check` が依頼を削除しているため、3.2 だけをやり直すと Agent は依頼を読めない）

`check` は成否にかかわらず依頼と終了の値の記録を削除する。戦略書は残す。

- **配置先**: `{output_dir}/{feature}_strategy.md`
- **ライフサイクル**: 計画書と同じ。全タスク完了時に計画書とともに存廃を利用者が選択する（`${CLAUDE_PLUGIN_ROOT}/docs/strategy_principles_spec.md`）

### 3.4 ユーザーレビューと承認

**Agent が戦略書を書くのは 1 回だけである。以後、戦略書は本スキルを実行している主体が責任を持って管理する。**

戦略書のパスを提示し（全文をチャットに転記しない。利用者はファイルを開いて読む）、AskUserQuestion で承認を得る。修正要望があれば、利用者と確かめながら自ら Read・Edit で直し、承認を得たら Phase 4 へ進む。

---

## Phase 4: 計画書の作成・更新

### 4.1 更新モード: 既存作業の確認

既存計画書がある場合（更新モード）、以下を必ず確認する:

1. **要件定義書への反映確認** — 変更内容が要件定義書に追記・修正されているか
2. **設計書への反映確認** — 設計変更を伴う場合、設計書に反映されているか
3. **未着手タスクの把握** — 既存計画書の未完了タスクを整理

上記に未反映がある場合は AskUserQuestion を使用して先に更新するか確認する。

### 4.2 実装戦略に基づきタスクを抽出

`{output_dir}/{feature}_strategy.md` を Read し、実装戦略のフェーズ分割に従ってタスクを抽出・分割する:

1. 各フェーズ内のモジュールを「1 Agent 実行で完結する単位」に分割
2. フェーズ順序を尊重した優先度を設定（フェーズ1のタスク > フェーズ2のタスク）
3. 同一フェーズ内で依存関係を整理（依存される側から先に実装）
4. 並列実行可能なタスクを識別（依存関係がないタスク群）

**実装戦略書の必読化**: すべてのタスクの `required_files` に `{output_dir}/{feature}_strategy.md` を含める（戦略書は索引の対象外で、文書の識別子を持たない）。executor が単一タスクだけを実装する場合でも、全体戦略・フェーズ意図・リスク対策を理解したうえで実装判断できるようにするため。

**用語集の必読化**: 入力の設計書・要件定義書の冒頭にある用語集の ID（`用語集: [{ID}][{ラベル}]`。ID はリンクの表示名）ごとに、`Skill` ツールで `doc-structure` を、`args` を `find-in doc_type=glossary name={ID}` として呼んでパスを求め、その文書の frontmatter の `doc_link_id`（文書の識別子）を、すべてのタスクの `required_documents` に含める。executor が `[用語]` を日常の意味で読まないようにするため。冒頭に用語集の ID が無い文書からは、何も加えない。

**タスクの粒度・グループ化**: タスク・グループとも「1つの Agent 実行で完結する」単位であることを基準とする。詳細な判定基準は `plan_principles_spec.md`「タスクの粒度」「タスクグループ」節に従う（事前準備で読み込み済み）。

### 4.3 計画書の作成・更新

**出力方式**: AI はタスクの意味内容（`title` / `description` / `acceptance_criteria` 等）を決定するが、計画書ファイルへの書き込みと構造検証は script が行う（AI は計画書ファイルの形式・キー配置を意識する必要はない）。ファイル名は script が `{feature}_plan.json` として決定する（拡張子は `.json`）。

**タスクID採番**: プロジェクトのフォーマットルールに従う。ルールがない場合は `TASK-001`, `TASK-002` 等の連番。

タスク ID はこの計画書 1 件の中だけで閉じた連番である（他 feature・他ブランチの計画書の番号は無関係であり、参照しない）。新規タスクに ID を付与する際は、既存計画書（更新モードの場合）と組み立て中の候補 JSON の両方を通じて、既に使われている番号の最大値を自ら数え、その次の番号から連番で割り当てる。新規計画書（存在しない場合）は `TASK-001` から開始する。

**優先度**: プロジェクトのフォーマットルールに従う。ルールがない場合は数値が大きいほど優先度が高い（例: 1〜99）。実装戦略のフェーズ順序を反映すること。

**「やるべき内容」の記載原則・依存関係管理**: `plan_principles_spec.md`「『やるべき内容』の記載原則」「依存関係管理」節に従う（事前準備で読み込み済み）。依存関係は各タスクの `depends_on` 配列に落とし込み、計画書本体には依存関係マップを含めない。

**設計の節の指し方**: `plan_principles_spec.md`「対応の持ち方」「設計の節の指し方」「必読のフィールドの仕様」に従う（事前準備で読み込み済み）。各タスクの `design_section_ids` に、そのタスクが実現する設計の節の識別子（見出しの行末にあるもの）を、文書に書かれたとおりに 1 個以上書く。計画書には要件を書かない（要件と設計の対応は設計書の直書きが持つ）。識別子が付いていない設計書があるときは、`/forge:update-db-specs` を実行して識別子を付けてから、その文書を読み直す。識別子を自分で作らない・文書 ID・パス・見出しの名前で代えない。`design_section_ids` から求められる文書（設計の節・その節が直書き・リンクする要件の節・組になる基本の文書）を、`required_documents` に重ねて書かない。feature の外にある基本の文書（プロジェクト全体の基本設計など）は求められないので、タスクが読むべきかをタスクごとに判断し、読むべきなら `required_documents` に書く。

**候補 JSON の組み立てと書き込み**:

1. **候補 JSON を組み立てる**: `tasks` だけを持つ object を組み立てる。計画書には frontmatter・予約キーを付与しない（追加 feature の計画書かは、`design_section_ids` が指す設計の節を持つ設計書、または、その設計の節に識別子が直書きされた要件の節を持つ要件定義書の、いずれかの `feature_type: temporary-feature` を辿って判定できる）。更新モードでは既存計画書の `tasks` を引き継いで組み立てる。既存タスクの `task_id` は変更せず、新規タスクにのみ上記の採番ルールで新しい ID を割り当てる
2. **識別子を確かめる**: 全タスクの `design_section_ids` と `required_documents` の識別子を、重複を除いて空白区切りで並べた引数で、Skill ツールで `/forge:resolve-db-ids` を 1 回起動する。`all_located` が `true` でないときは、`problems` を読み、識別子の書き誤りなら候補 JSON を直してこの手順をやり直す。索引が古いときは `/forge:update-db-specs` を実行してからやり直す。解決できない識別子を残したまま書き込まない。返された `path` のファイルを Read し、`design_section_ids` に書いた識別子がすべて節（`kind` が `section`）であり、その `path` が設計書であること、`required_documents` に書いた識別子がすべて文書（`kind` が `document`）であることを確かめる。食い違えば候補 JSON を直してやり直す。確かめ終えたら、そのファイルを削除する
3. **候補 JSON を一時ファイルへ書く**: `Write` ツールで `.temp/forge/start-plan/plan-${CLAUDE_SESSION_ID}-{feature}.candidate.json` へ書く
4. **漏れを確かめる**: 要件・設計・計画の対応を、節の識別子でたどって求める。

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/plan/trace_links.py" report --feature "{feature}" \
     --plan-path ".temp/forge/start-plan/plan-${CLAUDE_SESSION_ID}-{feature}.candidate.json" \
     --scope-paths {当該 feature の入力文書のパス…}
   ```

   `--scope-paths` には 2.1 で計画の入力と確定した当該 feature の要件定義書・設計書のパスを渡す。2.3 の参照用の既存仕様は渡さない。パスから feature が分からない文書は、この指定で検査対象に加わる。

   - 終了コード 1 のときは、`errors` を報告して止まる
   - `design_omissions`（どのタスクにも受けられていない設計の節。設計漏れの候補）と `plan_omissions`（直書きしている設計の節がどのタスクにも無い要件の節）があれば、設計書を読んで確かめる。実装で実現する設計の節と、`plan_omissions` の要件の節は、それを受けるタスクを候補 JSON に足し、手順 2 からやり直す。`plan_omissions` は候補ではなく、根拠を添えて片づけない。基本設計の全体像など、タスクが実現するものではない設計の節だけを、根拠を添えて利用者への報告に載せる。計画書の中で要件や実現すべき設計の節を外さない
   - `requirement_omissions`（どの設計書にも直書きされていない、要件定義書の節。要件漏れの候補）と `unknown_identifiers`（設計書に直書きされた、要件定義書の節ではない識別子）があれば、要件定義書と設計書を読んで確かめる。概要・用語など要件でない節は、そう確かめて片づける。設計に落ちていない要件や、誤った識別子があれば、計画書では直せないので、利用者へ報告して止まる（設計書を直すのは `/forge:start-design`）
   - `unsupported_design_sections`（要件の識別子を直書きしていない設計の節。要件の無い設計の候補）は、設計の工程で確かめられているはずのものである。要件の無い設計だと判断したものがあれば、利用者へ報告して止まる
   - `problems` があれば、漏れの判定を確かにできない事実として、利用者へ報告する
5. **生成 script を 1 回実行する**。script が構造検証（`tasks` だけを持つこと・`tasks[]` 必須フィールド・enum 値等）と計画書の検査（依存の自己参照・存在しない先行・循環、`design_section_ids` の欠落）を行い、`{feature}_plan.json` へ書き出す。候補 JSON 側の入力ファイルは成否に関わらず script が自身で削除する:

   ```bash
   python3 "${CLAUDE_SKILL_DIR}/scripts/write_plan.py" \
     --input-file ".temp/forge/start-plan/plan-${CLAUDE_SESSION_ID}-{feature}.candidate.json" \
     --output-path "{出力先ディレクトリ}/{feature}_plan.json"
   ```

   exit code で分岐する:

   | exit code | 動作                                                                                                                                       |
   | --------- | ------------------------------------------------------------------------------------------------------------------------------------------ |
   | 0         | stdout の `output_path` を確認し、4.4 へ進む                                                                                               |
   | 20        | stdout の `errors` に従って候補 JSON を訂正し、Write から同じ手順をもう 1 回だけ実行する。2 回目も失敗した場合はエラーとして報告し中断する |

**作成場所**: 事前準備「出力先の解決」で確定した出力先ディレクトリ

### 4.4 完全性チェック

計画書のスキーマ検査と依存の構造の検査は 4.3 の script が行うため、AI は以下の**計画品質検査**（意味的な妥当性）のみを確認する:

- [ ] すべての `tasks[].required_files` に `{output_dir}/{feature}_strategy.md` が含まれている
- [ ] 入力の設計書・要件定義書の冒頭に用語集の ID がある場合、すべての `tasks[].required_documents` にその用語集の文書の識別子が含まれている
- [ ] 実装戦略のフェーズ分割がタスクの優先度に反映されているか
- [ ] 設計の節を、文書 ID・パス・見出しの名前ではなく、節の文書検索のための識別子で指しているか（4.3 の 2 で、すべて節として解決できたか）
- [ ] 4.3 の 4 で、設計漏れの候補をすべて確かめ、計画漏れを残さず、実装で実現する節がすべてタスクに受けられ、要件漏れの候補と要件の無い設計の候補をすべて確かめたか（`plan_principles_spec.md`「トレーサビリティ規範」）。基本設計だけで受ける要件は、その要件を直書きしている基本設計の節をタスクの `design_section_ids` に入れて受ける
- [ ] 漏れの判定を確かにできない事実（`problems`）と、タスクが実現するものではないと判断した設計の節とその根拠を、利用者へ報告したか

---

## Phase 5: AIレビュー

計画書作成・更新後に Skill ツールで `/forge:review` を `--auto` モードで実行する:

```
# Skill ツールで起動する
/forge:review --files {作成した計画書のファイルパス} --auto
```

対象はこのワークフローで作成・変更したファイル（差分）のみ。
Skill が失敗した場合は Phase 4.4 のチェック項目を手動で確認し、人間にレビューを依頼する。

---

## 完了処理

### specs ToC 更新

`/forge:update-db-specs` を実行する。

### commit/push 確認

commit/push の確認フローを担うスキル（例: `anvil:commit`）が available-skills にあれば呼び出す。無ければ `git add` → `git commit` の手順を案内する。

### 完了案内

作成したファイルパスとともに次のステップを案内する:

```
計画書を作成しました:
  → {実装戦略書パス}
  → {計画書パス}

次のステップ:
  /forge:start-implement {feature}    # タスクの実行を開始

※ 実装戦略書・計画書は一時文書です。全タスク完了時に、残すか削除するかを確認します。
```
