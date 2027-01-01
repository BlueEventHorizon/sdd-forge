---
name: review
description: |
  コード・設計書・要件定義書・計画書・UI を、常駐レビュアー（文脈を保って続けて使う、別の AI の会話）に見せ、
  返った所見を実物と照合して修正まで行う（採否を確認したうえでファイルを編集する）。CrossTalk を使う。
  対象は未 commit 差分・ブランチ差分・指定ファイル・指定ディレクトリから選ぶ。
  トリガー句: "レビューして", "コードレビューして", "設計書をレビューして",
  "差分をレビューして", "未解決の所見を要約して"。
user-invocable: true
argument-hint: "[--diff|--branch|--files a.md,...|--dirs d1/,...] [--interactive|--auto] [--focus \"重点観点\"] [--scope \"到達目標\"] [--include-minor] [--backend claude|codex]"
allowed-tools: Skill, Read, Write, Edit, Bash, AskUserQuestion, SendMessage, mcp__crosstalk__whoami, mcp__crosstalk__resume_agent, mcp__crosstalk__register_agent, mcp__crosstalk__list_agents, mcp__crosstalk__list_threads, mcp__crosstalk__create_thread, mcp__crosstalk__send_message, mcp__crosstalk__read_thread
---

このスキルは、レビューの依頼・所見の照合・修正・再レビューだけを行う。親が依頼している他の作業（実装等）を引き継いではならない。

> このスキル自身を Skill ツールで再起動しない（自己再帰禁止）。

このスキルを実行している AI を「レビュー本体」と呼ぶ。レビュー本体は、常駐レビュアーに見る範囲と進め方を任せ、返った所見を自分で確かめて、採否を決める。所見は気づきであり、指示ではない。

## コマンド構文

```text
/forge:review [--diff | --branch | --files a.md,b.py,... | --dirs d1/,d2/,...] [--interactive | --auto] [--focus "<重点観点>"] [--scope "<到達目標と意図的な未実装>"] [--include-minor] [--project-rules <識別子>,...] [--project-specs <識別子>,...] [--backend claude|codex]
```

| 引数                                         | 既定            | 意味                                                                                                                  |
| -------------------------------------------- | --------------- | --------------------------------------------------------------------------------------------------------------------- |
| `--diff` / `--branch` / `--files` / `--dirs` | `--diff`        | 対象軸。未 commit の差分 / 起点のブランチから分かれた後の全変更 / 指定したファイル / 指定したディレクトリの配下すべて |
| `--interactive` / `--auto`                   | `--interactive` | 直せる所見のすべてに採否を聞く / 直し方に確信のある所見は確認なしに直し、ほかは採否を聞く                             |
| `--focus`                                    | なし            | 特に注意してほしいこと。通常のレビューに加えるもので、見る範囲を絞るものではない                                      |
| `--scope`                                    | なし            | 今回の変更が到達すべき範囲と、意図的に含めなかったもの。範囲外の指摘を封じるものではない                              |
| `--include-minor`                            | なし            | 致命的な所見に加えて、軽微な問題も返してもらう                                                                        |
| `--project-rules` / `--project-specs`        | なし            | 呼び出し元が集めたルール・仕様の、文書検索のための識別子。レビュアーに情報源として伝える                              |
| `--backend`                                  | 手順 1 で決まる | レビュアーに使う AI                                                                                                   |

引数には自然文が混ざってよい。AI が意図を読み取る。

- **対象軸の二重指定はエラーとする**: `--diff` と `--files` などを同時に指定されたら、どちらかを推定せず、指定し直すよう伝えて終える
- 対象が足りない・曖昧なときは、AskUserQuestion で確かめる
- `--focus` と `--scope` は、利用者の言葉のまま渡す。要約しない。「特に〜を見て」「〜は後でやるので見なくてよい」のような口頭の指示からも拾う
- `--project-rules` と `--project-specs` にパスが渡されたら、依頼には加えず、識別子で渡すよう伝えて続ける
- `--codex` と `--claude` は、このスキルの引数ではない。無視することを警告して続ける。`--backend` の値として解釈しない

## 手順

「止まる」と書いた所では、理由と、次にできることを示し、「終わり方」の節に従って終える。

`{backend}` は手順 1 で決まった AI、`{work_dir}` は手順 4 で得た作業フォルダの絶対パスである。

### 1. 使う AI を決める

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/resolve_review_backend.py" --project-root "${CLAUDE_PROJECT_DIR}" [--backend {name}]
```

`--backend` は、指定されたときだけ付ける。終了コードが 1 なら、`errors` を示して止まる。別の AI に替えない。

### 2. 対象の起点を確かめ、始める内容を示す

`--branch` のときだけ、起点の候補を求める。

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/analyze_branch_point.py" --project-root "${CLAUDE_PROJECT_DIR}"
```

`candidates` は分岐が新しい順に並ぶ。先頭を推奨として AskUserQuestion で確かめ、起点を決める。`status` が `error`、`candidates` が空、`target_branch` が `null` のどれかなら、止まる。

始める前に、解釈した引数を表で示す。載せるのは、対象軸（`--branch` なら起点も）、`--interactive` か `--auto` か、使う AI とその由来（手順 1 の `source`）、`--focus` と `--scope` の本文、`--include-minor` の有無、渡された識別子、無視した引数である。

### 3. CrossTalk の登録を整える

CrossTalk のツールが見つからなければ、導入と接続が要ることを示して止まる。

1. `whoami` で確かめる。登録済みなら、その宛名をそのまま使う。付け替えない
2. 未登録なら、`resume_agent` で元の宛名に戻す。元の宛名が会話から分からず、`list_agents` に、この作業ツリーで使っていたと思われる宛名（レビュアーのものと、3 の固定の宛名を除く）があるときは、候補を示して AskUserQuestion で確かめる
3. 戻す宛名が無ければ、固定の宛名 `<作業ツリーのディレクトリ名>@claude:review-requester` を使う。すでに作られていれば `resume_agent` で戻し、無ければ `register_agent` を `unique: true` で呼ぶ
4. もう一度 `whoami` で、宛名が合うことを確かめる

整えられなければ、別の名前で登録せず、止まる。以後のやりとりの前にも登録を確かめ、外れていれば、ここで使った宛名に戻す。

### 4. 作業フォルダと対象の一覧を作る

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/review_work.py" begin --project-root "${CLAUDE_PROJECT_DIR}" --session "${CLAUDE_SESSION_ID}"
```

- 終了コード 0: `work_dir` を控える
- 終了コード 3: 同じセッションの作業フォルダが残っている。会話から、中断したレビューの残りだと分かれば、「終わり方」の `end` を実行して始め直す。分からなければ、消さずに AskUserQuestion で確かめる
- 終了コード 1: `errors` を示して止まる

続けて、対象の一覧を書く。一覧を自分で書き写さない。

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/resolve_targets.py" --project-root "${CLAUDE_PROJECT_DIR}" --mode {diff|branch|files|dirs} [--files {a,b,...}] [--dirs {d1,d2,...}] [--base-branch {base}] | python3 "${CLAUDE_SKILL_DIR}/scripts/review_work.py" put-targets --project-root "${CLAUDE_PROJECT_DIR}" --session "${CLAUDE_SESSION_ID}"
```

- `--base-branch` は `--branch` のときに必ず付け、手順 2 で決めた起点を渡す
- 終了コードが 0 でなければ、`errors` を示して止まる
- 成功したら、`targets_path` のファイルを Read する。この `files` を、最後まで「直してよい対象」として使う

### 5. レビュアーの会話を確保する

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/review/resident_reviewer.py" ensure --backend {backend} --project-root "${CLAUDE_PROJECT_DIR}" [--model "{model}"]
```

- `--model` は `claude` のときに必ず付け、自分が動いているモデルの ID を渡す
- 新しく起動するときは数分かかることがある。Bash の時間の上限を長く取る
- 終了コードが 0 でなければ、`errors` と必要な準備を示して止まる
- 出力の `name`・`conversation_id`・`reviewer_name`・`continued` を控える。`continued` が偽なら、新しい会話である

`list_agents` で、`reviewer_name` の宛名があることを確かめ、`address` を記録する。無ければ、レビュアーが CrossTalk に登録できなかったとして止まる。

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/review/resident_reviewer.py" note --backend {backend} --project-root "${CLAUDE_PROJECT_DIR}" [--address "{address}"] [--thread {thread} --request {request}]
```

ここでは `--address` だけを付ける。

### 6. 変わったファイルを求める

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/review/resident_reviewer.py" changes --backend {backend} --project-root "${CLAUDE_PROJECT_DIR}"
```

依頼を書く直前に呼ぶ。新しい会話でも呼ぶ（次の依頼で比べる元になる）。`known` が偽なのは「分からない」であり、「変わっていない」ではない。

### 7. 依頼を送る

`${CLAUDE_SKILL_DIR}/docs/request_guide.md` を Read し、その型で依頼を書く。規範や関連する文書を、依頼のために検索しない。探すのはレビュアーである。

1. CrossTalk が送信の確認の画面を出すことがあることと、5 分以内に承認しないと送られないことを、利用者に知らせる
2. `list_threads` で、相手がこのレビュアーの、終了していないスレッドを探す。あれば `send_message`、無ければ `create_thread` で送る
3. `sent` が偽なら、送られていない。合図を出さず、依頼が送られていないことを示して止まる
4. 送れたかが分からないときは、`read_thread` で確かめてから、送り直すかを決める
5. 送れたら、手順 5 の `note` を `--thread` と `--request` で呼び、スレッドと依頼の発言の番号を記録する。失敗しても続ける（次の依頼で「分からない」と伝わることがあるだけである）

このレビューの最初の依頼の番号を控える（手順 11 で使う）。

### 8. 合図を出して待つ

`request_guide.md` の型で合図を書く。

**`claude` のとき**: `SendMessage` で、手順 5 の `name` を宛先に合図を送る。届けられなければ、下の表の終了コード 3 と同じに扱う。送れたら、次をバックグラウンドの Bash で実行する。

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/review/resident_reviewer.py" wait --backend claude --project-root "${CLAUDE_PROJECT_DIR}" [--after-approval]
```

**`codex` のとき**: 合図を `{work_dir}/signal-{依頼の番号}.txt` に Write で書き、次をバックグラウンドの Bash で実行する。この script が、合図を届けて待つ。

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/review/resident_reviewer.py" signal --backend codex --project-root "${CLAUDE_PROJECT_DIR}" --message-file "{signal_file}"
```

レビュアーの応答を待っていることと、待つのをやめられることを利用者に知らせ、ターンを終えて完了の通知を待つ。`ScheduleWakeup` で待たない。

| 終了コード | すること                                                                                                                                       |
| ---------- | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| 0          | 手順 9 へ進む。`observed_busy` が偽でも同じである                                                                                              |
| 3          | 手順 9 へ進む。結果が届いていれば使い、無ければ「結果なし」とする                                                                              |
| 4          | `waitingFor` と、`claude attach {conversation_id}` で承認の画面を開けることを利用者に知らせ、`wait` を `--after-approval` 付きで、もう一度待つ |
| 1          | `errors` を示して止まる                                                                                                                        |

利用者が待つのをやめると言ったら、実行中のバックグラウンドの Bash を止めてから、終了コード 3 と同じに扱う。レビューそのものをやめると言ったら、止めてから「終わり方」へ進む。

### 9. 結果を読んで検査する

`read_thread` で、依頼の番号より後の、レビュアーの発言だけを読み、上から順に判定する。

1. `request` が今回の依頼の番号と違う発言は、使わない
2. 今回の番号の発言が無ければ「結果なし」、JSON として読めない発言だけがあれば「足りない」
3. 依頼の「返し方」で求めた項目が欠けていれば「足りない」。欠けた項目を挙げる
4. すべてそろえば「使える」

| 判定     | すること                                                                                                                                                                                                                                          |
| -------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 使える   | 下の「読まれなかった対象」を確かめて、手順 10 へ進む                                                                                                                                                                                              |
| 結果なし | 下の `finish` で会話を終わらせ、手順 5・6 を経て、新しい会話に、同じ依頼を新しい発言として**1 回だけ頼み直す**（手順 7 から）。`finish` が失敗したら、`errors` を示して止まる                                                                     |
| 足りない | 同じ会話に、足りない項目の**書き直しを 1 回だけ頼む**（手順 7 の 1〜4 で送り、手順 8 へ）。`changes` と `note` は呼ばない（変わったファイルを伝えないので、比べる元を進めると変更が漏れる）。今回の依頼の番号は、書き直しを頼んだ発言の番号になる |

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/review/resident_reviewer.py" finish --backend {backend} --project-root "${CLAUDE_PROJECT_DIR}"
```

頼み直しと書き直しは、それぞれ 1 回の依頼につき 1 回だけである。頼み直した後も、書き直しを頼んだ後も、数え直さない。それでも使える結果が得られなければ、起きたことと、調べる手がかり（`claude` なら `claude logs {conversation_id}`、`codex` なら `signal` の `errors`）を示して止まる。

**所見なしとしてよいのは、「使える」と判定し、所見が 0 件のときだけである。**

**読まれなかった対象**: 対象の一覧のうち、`read_files` に無いファイルである。あれば、残りを頼むか、最後の報告に載せる。黙って通さない。残りを頼むときは、手順 4 の対象の一覧を書くコマンドを、`--mode files` と読まれなかったファイルで実行して一覧を書き換え、手順 6 から行う。届いた所見は、先の所見と合わせて手順 10 で扱う。頼んでも読まれなかったものは、報告に載せる。その後の再レビューでは、一覧を最初の対象に戻す。

### 10. 照合して直す

所見ごとに、指された箇所を今の内容で読み、問題が実在するかを自分で確かめて分ける。

| 判断                                                 | `--auto`                                   | `--interactive`  |
| ---------------------------------------------------- | ------------------------------------------ | ---------------- |
| 実在し、直し方に確信がある                           | 直す                                       | 採否を聞く       |
| 実在するが、直し方に確信が無い                       | 採否を聞く                                 | 採否を聞く       |
| 規範の文書の側に誤りがある、または位置を特定できない | 採否を聞く                                 | 採否を聞く       |
| 実在しない                                           | 退けて理由を示す                           | 退けて理由を示す |
| 実在するかを確かめられない                           | 問い返す。それでも決まらなければ採否を聞く | 同じ             |

- 問い返すときは、手順 6 から、所見への問い返しとして頼む
- 採否を聞く所見があれば、先に手順 11 を行う
- 直すものが無ければ、「終わり方」へ進む

直し始める前に 1 回、比べる元を得る。`{target_files}` は、手順 4 で控えた「直してよい対象」の JSON の配列である。

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/capture_syntax_baseline.py" --project-root "${CLAUDE_PROJECT_DIR}" --files-json '{target_files}'
```

所見 1 件ごとに、次を行う。

1. `Edit` で、その所見が指す箇所だけを直す。関連する体裁の修正やリファクタリングを混ぜない。文書に見出しを足すときは、Skill ツールで `/doc-link:issue-dlid` を足す数を引数に呼び、返った識別子を見出しの行末に付ける。既存の見出しの識別子は、文言を直しても変えない
2. 構文と、対象の外を変えていないかを確かめる。`{modified_files}` は、この所見のために変えたファイルの JSON の配列（プロジェクトルートからのパス）、`{baseline}` は上の出力の全体である

   ```bash
   python3 "${CLAUDE_SKILL_DIR}/scripts/verify_fix_safety.py" --project-root "${CLAUDE_PROJECT_DIR}" --allowed-files-json '{target_files}' --modified-files-json '{modified_files}' --baseline-json '{baseline}'
   ```

3. 結果に応じて扱う

   | 結果                   | すること                                                                                                 |
   | ---------------------- | -------------------------------------------------------------------------------------------------------- |
   | `allowlist_violations` | 対象の外のファイルを変えている。所見を直すための正しい波及なら、残して理由を報告する。そうでなければ戻す |
   | `syntax_errors`        | 直すか、戻す。戻したら、残った所見として報告する                                                         |
   | `syntax_unverified`    | 構文を確かめられなかった。変更は残し、そのファイルと理由を報告する                                       |

戻すときは、「自分の編集を戻す」に従う。

直したら、手順 6 から再レビューを頼む。回数の上限は無い。対応の要る所見が無くなるか、利用者が終えると決めたら、「終わり方」へ進む。前に直した所見と同じ問題がまた返ったら、続けるかを AskUserQuestion で確かめる。

### 11. 採否を利用者に聞く

`/forge:consult` に委ねる。起動の前に、次を会話に示す。

- 採否を聞く所見ごとに、識別子と内容、採否の見立てと理由、直し方に確信があるか
- 確認なしに直す所見と、退けた所見（報告だけの項目として）。それぞれの理由
- `{work_dir}`
- review-id: スレッドの番号と、このレビューの最初の依頼の番号を `-` でつないだ値

示したら、Skill ツールで `/forge:consult` を起動する。返るのは、所見の識別子ごとの採否と理由、まとめて直すと承諾された所見の識別子と件数、未判断の件数である。

| 返ったもの                   | すること                                                               |
| ---------------------------- | ---------------------------------------------------------------------- |
| 採る（まとめての承諾を含む） | 手順 10 で直す。位置が分からない所見は直さず、残った所見として報告する |
| 採らない                     | 退けた所見として、理由とともに報告する                                 |
| 保留する・決めずに終えた     | 直さず、残った所見として報告する。未判断の件数も示す                   |

利用者が途中で終えたときは、採ると決まった所見を直したら、再レビューを頼まずに「終わり方」へ進む。

## 自分の編集を戻す [MANDATORY]

戻してよいのは、今回のレビューで自分が行った編集だけである。**修正を戻すために、`git checkout`・`git restore`・`git stash` を使わない。** レビューの前からあった未 commit の変更まで消え、git の履歴からも戻せない。

1. 戻す直前にファイルを読み、自分が編集した箇所（関数や節）に、自分の書いた文字列がそのまま残っていることを確かめる。同じ文字列が別の箇所にあるだけなら、戻さない
2. `Edit` で、自分の書いた文字列を元の文字列に置き換える。その箇所だと分かる前後の文を、必ず含める。文字列を消しただけの編集も同じである

- `Edit` が失敗したとき、自分が何を書いたかを確かめられないとき（会話が圧縮された後など）は、戻さず、その箇所を利用者に知らせる
- 修正で新しく作ったファイルは、今の内容が自分の書いたとおりなら消してよい。違えば消さず、利用者に知らせる

## 終わり方

**レビューがどの経路で終わるときも、この節を通る。** 所見が無くなったとき、利用者が終えると決めたとき、途中で止まるときのすべてである。

1. 報告する。載せるのは次のとおりである
   - 直した所見と、直した内容
   - 退けた所見と、その理由
   - 対応せずに残した所見
   - 読まれなかった対象
   - レビュアーが確かめきれなかったこと
   - 戻さずに残した編集、構文を確かめられなかったファイル、対象の外に残した変更（あれば）
2. 報告した後に、作業フォルダを消す。失敗したら、`errors` を利用者に知らせる。このレビューで作業フォルダを作っていないとき（手順 4 の終了コード 3 のまま止まったときを含む）は、消さない

   ```bash
   python3 "${CLAUDE_SKILL_DIR}/scripts/review_work.py" end --project-root "${CLAUDE_PROJECT_DIR}" --session "${CLAUDE_SESSION_ID}"
   ```

- 対応の要る所見を残して終えるときは、そのことを報告の先頭に書く
- 使える結果を得られずに止まるときは、レビューが成立しなかったことを先頭に書く。所見なしや承認とは書かない
- レビュアーの会話は終わらせない。次のレビューで続けて使う
