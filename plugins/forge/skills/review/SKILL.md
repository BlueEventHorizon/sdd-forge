---
name: review
description: |
  コード・設計書・要件定義書・計画書・UI を、常駐レビュアー（文脈を保って続けて使う、別の AI の会話）に見せ、
  返った所見を実物と照合して修正まで行う（採否を確認したうえでファイルを編集する）。
  対象は未 commit の変更・ブランチの変更か、言葉で指定する。指定が無ければ自動で決める。
  トリガー句: "レビューして", "コードレビューして", "設計書をレビューして",
  "差分をレビューして", "未解決の所見を要約して"。
user-invocable: true
argument-hint: "[--diff|--branch [ベース]|--target \"対象\"] [--interactive|--auto] [--focus \"重点観点\"] [--scope \"到達目標\"] [--level critical|major|minor] [--backend claude|codex]"
allowed-tools: Skill, Read, Write, Edit, Bash, AskUserQuestion, SendMessage
---

このスキルは、レビューの依頼・所見の照合・修正・再レビューだけを行う。親が依頼している他の作業（実装等）を引き継いではならない。

> このスキル自身を Skill ツールで再起動しない（自己再帰禁止）。

このスキルを実行している AI を「レビュー本体」と呼ぶ。レビュー本体は、常駐レビュアーに見る範囲と進め方を任せ、返った所見を自分で確かめて、採否を決める。所見は気づきであり、指示ではない。

## コマンド構文

```text
/forge:review [--diff | --branch [<ベース>] | --target "<対象>"] [--interactive | --auto] [--focus "<重点観点>"] [--scope "<到達目標と意図的な未実装>"] [--level critical|major|minor] [--project-rules <識別子>,...] [--project-specs <識別子>,...] [--backend claude|codex]
```

| 引数                                  | 既定            | 意味                                                                                                                                                                                       |
| ------------------------------------- | --------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `--diff` / `--branch` / `--target`    | 自動で決める    | 対象。まだ commit していない変更 / ベースのブランチから分かれた後の変更すべて（ベースを省略したら、`develop`・`main` などの統合先のうち、いちばん近くで分かれたもの） / 言葉で指定したもの |
| `--interactive` / `--auto`            | `--interactive` | 直す前に採否を聞く / 聞かない。直し方に確信のある所見だけを直し、残りは最後に報告する。途中で一度も聞かない                                                                                |
| `--focus`                             | なし            | 特に注意してほしいこと。通常のレビューに加えるもので、見る範囲を絞るものではない                                                                                                           |
| `--scope`                             | なし            | 今回の変更が到達すべき範囲と、意図的に含めなかったもの。範囲外の指摘を封じるものではない                                                                                                   |
| `--level`                             | `major`         | どの程度の問題まで見つけてほしいか。致命的 / 重要なものまで / 軽微なものまで。「致命的なものだけ見て」のような言葉からも拾う                                                               |
| `--project-rules` / `--project-specs` | なし            | 呼び出し元が集めたルール・仕様の、文書検索のための識別子。レビュアーに情報源として伝える                                                                                                   |
| `--backend`                           | 手順 1 で決まる | レビュアーに使う AI                                                                                                                                                                        |

引数には自然文が混ざってよい。AI が意図を読み取る。

- 利用者は、対象を言葉で頼むことが多い。「コミットしていない変更」なら `--diff`、「develop をベースに全部」なら `--branch develop`、それ以外は `--target` として扱う
- **対象の二重指定と、`--interactive` と `--auto` の同時指定は、エラーとする**: `--diff` と `--target` などの対象を 2 つ以上、または `--interactive` と `--auto` の両方を指定されたら、どちらかを推定せず、指定し直すよう伝えて終える
- `--focus` と `--scope` は、利用者の言葉のまま渡す。要約しない。「特に〜を見て」「〜は後でやるので見なくてよい」のような口頭の指示からも拾う
- `--project-rules` と `--project-specs` にパスが渡されたら、依頼には加えず、識別子で渡すよう伝えて続ける
- `--codex` と `--claude` は、このスキルの引数ではない。無視することを警告して続ける。`--backend` の値として解釈しない
- **対象を決めるために、利用者に聞いて待たない。** 利用者がその場にいないことがある。外れても、レビューは読むだけなので、やり直せばよい

## 手順

「止まる」と書いた所では、理由と、次にできることを示し、「終わり方」の節に従って終える。

`{input}` は `${CLAUDE_PROJECT_DIR}/.temp/forge/review/input_${CLAUDE_SESSION_ID}` である。`{backend}` は手順 1 で決まった AI、`{review_id}`・`{round_number}`・`{review_dir}` は手順 4 で得た値である。

### 1. 使う AI を決める

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/resolve_review_backend.py" --project-root "${CLAUDE_PROJECT_DIR}" [--backend {name}]
```

`--backend` は、指定されたときだけ付ける。終了コードが 1 なら、`errors` を示して止まる。別の AI に替えない。

### 2. 対象を決め、始める内容を示す

対象は、レビュアーに日本語の文で伝える。ファイルを並べない。何をどう読むかは、レビュアーが決める。

**`--target` のとき**: 利用者の言葉から、何を見てほしいかを 1〜2 文で書き、`{input}_target.txt` に Write で書く。ファイルやディレクトリの場所は、フルパスにする。利用者が付けた範囲（「認証まわりだけ」など）を落とさない。

**それ以外のとき**: 次を実行する。`{target_file}` は `{input}_target.txt` である。`--diff` か `--branch` は、指定されたときだけ付ける。

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/resolve_target.py" --project-root "${CLAUDE_PROJECT_DIR}" --output "{target_file}" [--diff] [--branch {base}]
```

ベースの名前が指定されていなければ、`--branch` だけを付ける。終了コードが 1 なら、`errors` を示して止まる。

始める前に、「{対象の文}をレビューします。違うときは言ってください」と示し、**返事を待たずに進む**。使う AI とその由来（手順 1 の `source`）、`--auto` かどうか、`--level`、`--focus`・`--scope`・渡された識別子・無視した引数があれば、それも示す。違うと言われたら、実行中のバックグラウンドの Bash を止め、手順 6 の `finish` で会話を終わらせ、「終わり方」の 2 のとおりに前の依頼を消してから、この手順からやり直す。

### 3. レビュアーの会話を確保する

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/review/resident_reviewer.py" ensure --backend {backend} --project-root "${CLAUDE_PROJECT_DIR}" [--model "{model}"]
```

- `--model` は `claude` のときに必ず付け、自分が動いているモデルの ID を渡す
- 新しく起動するときは数分かかることがある。Bash の時間の上限を長く取る
- 終了コードが 0 でなければ、`errors` と必要な準備を示して止まる
- 出力の `name` と `conversation_id` を控える

### 4. 依頼を公開する

依頼の JSON も合図の文も、script が作る。自分で書かない。規範や関連する文書を、依頼のために検索しない。探すのはレビュアーである。

`--scope`・`--focus` があれば、利用者の言葉のまま、`{input}_scope.txt`・`{input}_focus.txt` に Write で書き、そのパスを渡す。公開できたら、渡したファイルは script が消す。

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/review/publish_request.py" "${CLAUDE_PROJECT_DIR}" --backend {backend} --guide "${CLAUDE_SKILL_DIR}/docs/request_guide.md" [--target-file "{target_file}"] [--level {level}] [--scope-file "{scope_file}"] [--focus-file "{focus_file}"] [--reference-ids {identifiers}] [--review-id {review_id} --round-number {round_number}] [--fixed {fixed_ids}] [--left {left_ids}] [--rejected-file "{rejected_file}"] [--questions-file "{questions_file}"]
```

- `--target-file` は、最初の依頼で必ず付ける。再レビューでは付けない（最初の依頼の対象が使われる）
- `--reference-ids` には、`--project-rules` と `--project-specs` の識別子を空白区切りで渡す
- `--review-id` から後ろは、再レビューのときだけ付ける（手順 7）
- 終了コードが 0 でなければ、`errors` を示して止まる

### 5. 合図を出して待つ

**`claude` のとき**: `signal_path` のファイルを Read し、その全文を、変えずに `SendMessage` で、手順 3 の `name` を宛先に送る。届けられなければ、下の表の終了コード 3 と同じに扱う。送れたら、次をバックグラウンドの Bash で実行する。

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/review/resident_reviewer.py" wait --backend claude --project-root "${CLAUDE_PROJECT_DIR}" [--after-approval]
```

**`codex` のとき**: 次をバックグラウンドの Bash で実行する。この script が、合図を届けて待ち、返答を結果として受け取る。

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/review/resident_reviewer.py" signal --backend codex --project-root "${CLAUDE_PROJECT_DIR}" --review-id {review_id} --round-number {round_number}
```

レビュアーの応答を待っていることと、待つのをやめられることを利用者に知らせ、ターンを終えて完了の通知を待つ。`ScheduleWakeup` で待たない。

| 終了コード | すること                                                                                                                                       |
| ---------- | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| 0・3       | 手順 6 へ進む。`observed_busy` が偽でも同じである                                                                                              |
| 4          | `waitingFor` と、`claude attach {conversation_id}` で承認の画面を開けることを利用者に知らせ、`wait` を `--after-approval` 付きで、もう一度待つ |
| 1・5       | `errors` を示して止まる                                                                                                                        |

利用者が待つのをやめると言ったら、実行中のバックグラウンドの Bash を止めてから、終了コード 3 と同じに扱う。レビューそのものをやめると言ったら、止めてから「終わり方」へ進む。

### 6. 結果を受け取る

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/review/body_resolve_findings.py" "${CLAUDE_PROJECT_DIR}" {review_id} {round_number}
```

- 終了コード 0: `path` のファイルを Read する。**所見なしとしてよいのは、このとき `findings` が 0 件の場合だけである**
- 終了コード 1 で、`errors` が `target_unreadable` を示す: レビュアーが対象を読めなかった。止まる
- そのほかの終了コード 1: 結果を受け取れていない。次の `finish` で会話を終わらせ、手順 3 で新しい会話を確保し、同じ依頼の合図を**1 回だけ頼み直す**（手順 5 から。依頼は公開し直さない）。それでも得られなければ、起きたことと、調べる手がかり（`claude` なら `claude logs {conversation_id}`、`codex` なら `signal` の `errors`）を示して止まる

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/review/resident_reviewer.py" finish --backend {backend} --project-root "${CLAUDE_PROJECT_DIR}"
```

`finish` が失敗したら、`errors` を示して止まる。

### 7. 照合して直す

返った所見は、求めた程度かどうかによらず、すべて自分で評価する。所見ごとに、指された箇所を今の内容で読み、問題が実在するかと、どの程度の問題かを確かめて分ける。レビュアーが書いた `level` は見立てであり、決めるのは自分である。

| 判断                                                 | `--auto`                                                   | `--interactive`                            |
| ---------------------------------------------------- | ---------------------------------------------------------- | ------------------------------------------ |
| 実在し、直し方に確信がある                           | 直す                                                       | 採否を聞く                                 |
| 実在するが、直し方に確信が無い                       | 直さず、残った所見として報告する                           | 採否を聞く                                 |
| 規範の文書の側に誤りがある、または位置を特定できない | 直さず、残った所見として報告する                           | 採否を聞く                                 |
| 実在しない                                           | 退けて理由を示す                                           | 退けて理由を示す                           |
| 実在するかを確かめられない                           | 問い返す。それでも決まらなければ、残った所見として報告する | 問い返す。それでも決まらなければ採否を聞く |

- `--auto` では、採否を聞かない。残した所見は、理由と直し方の案を添えて、最後に 1 回だけまとめて報告する
- `--interactive` で採否を聞く所見があれば、直し始める前に、手順 8 でまとめて聞く
- 直すものも問い返すものも無ければ、下の「次の程度へ進む」へ進む

直し始める前に 1 回、比べる元を得る。`{target_files}` は、直すと決めた所見が指すファイルの JSON の配列（プロジェクトルートからのパス）である。

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/capture_syntax_baseline.py" --project-root "${CLAUDE_PROJECT_DIR}" --files-json '{target_files}'
```

所見 1 件ごとに、次を行う。

1. `Edit` で、その所見が指す箇所だけを直す。関連する体裁の修正やリファクタリングを混ぜない。文書に見出しを足すときは、Skill ツールで `/doc-link:issue-dlid` を足す数を引数に呼び、返った識別子を見出しの行末に付ける。既存の見出しの識別子は、文言を直しても変えない
2. 構文と、所見が指すファイルの外を変えていないかを確かめる。`{target_files}` は上と同じ、`{modified_files}` は、この所見のために変えたファイルの JSON の配列（プロジェクトルートからのパス）、`{baseline}` は上の出力の全体である

   ```bash
   python3 "${CLAUDE_SKILL_DIR}/scripts/verify_fix_safety.py" --project-root "${CLAUDE_PROJECT_DIR}" --allowed-files-json '{target_files}' --modified-files-json '{modified_files}' --baseline-json '{baseline}'
   ```

3. 結果に応じて扱う

   | 結果                   | すること                                                                                                         |
   | ---------------------- | ---------------------------------------------------------------------------------------------------------------- |
   | `allowlist_violations` | 所見が指していないファイルを変えている。所見を直すための正しい波及なら、残して理由を報告する。そうでなければ戻す |
   | `syntax_errors`        | 直すか、戻す。戻したら、残った所見として報告する                                                                 |
   | `syntax_unverified`    | 構文を確かめられなかった。変更は残し、そのファイルと理由を報告する                                               |

戻すときは、「自分の編集を戻す」に従う。

**再レビューを頼む**: 直したとき、または問い返すときに、次の順で行う。回数の上限は無い。

1. 次の回の置き場を作る。返った `round_number` を、以後の `{round_number}` とする

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/review/advance_round.py" "${CLAUDE_PROJECT_DIR}" {review_id} {round_number}
   ```

2. 退けた所見と、問い返す所見があれば、`[{"finding_id": 2, "reason": "…"}]` の形で、`{input}_rejected.json`・`{input}_questions.json` に Write で書く。`reason` は、退けた理由か、納得できない根拠である
3. 手順 4 のコマンドを、`--target-file` を除き、`--review-id` から後ろを足して実行する。今回の回の所見を、`--fixed`（直した）・`--left`（対応せずに残した）・`--rejected-file`・`--questions-file` のどれか 1 つに、もれなく入れる。手順 5 へ進む

前に直した所見と同じ問題がまた返ったら、続けるかを AskUserQuestion で確かめる。`--auto` では聞かず、その所見を残った所見として「終わり方」へ進む。

**次の程度へ進む**: 求めた程度の問題が無くなったら、`--level` の次の程度（`critical` の次は `major`、その次は `minor`）まで見てもらうかを、AskUserQuestion で聞く。進むなら、`--level` だけを変えて、上の「再レビューを頼む」を行う。進まないとき、次が無いとき、`--auto` のときは、「終わり方」へ進む。`--auto` では、次の程度へ進めることを報告に書く。

### 8. 採否を利用者に聞く

`--interactive` のときだけ行う。`/forge:consult` に委ねる。起動の前に、次を会話に示す。

- 採否を聞く所見ごとに、識別子と内容、採否の見立てと理由、直し方に確信があるか
- 退けた所見（報告だけの項目として）と、その理由
- `{review_dir}` と `{review_id}`

示したら、Skill ツールで `/forge:consult` を起動する。返るのは、所見の識別子ごとの採否と理由、まとめて直すと承諾された所見の識別子と件数、未判断の件数である。

| 返ったもの                   | すること                                                              |
| ---------------------------- | --------------------------------------------------------------------- |
| 採る（まとめての承諾を含む） | 手順 7 で直す。位置が分からない所見は直さず、残った所見として報告する |
| 採らない                     | 退けた所見として、理由とともに報告する                                |
| 保留する・決めずに終えた     | 直さず、残った所見として報告する。未判断の件数も示す                  |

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
   - レビューした対象（手順 2 の文）
   - 直した所見と、直した内容
   - 退けた所見と、その理由
   - 対応せずに残した所見と、その理由・直し方の案
   - レビュアーが確かめきれなかったこと
   - 戻さずに残した編集、構文を確かめられなかったファイル、所見が指していないファイルに残した変更（あれば）
2. 報告した後に、このレビューの依頼と結果を消す。失敗したら、`errors` を利用者に知らせる。依頼を公開していないときは、要らない

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/review/delete_review.py" "${CLAUDE_PROJECT_DIR}" {review_id}
   ```

- 対応の要る所見を残して終えるときは、そのことを報告の先頭に書く
- 使える結果を得られずに止まるときは、レビューが成立しなかったことを先頭に書く。所見なしや承認とは書かない
- レビュアーの会話は終わらせない。次のレビューで続けて使う
