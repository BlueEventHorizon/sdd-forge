---
name: update-db-links
description: |
  文書の参照（リファレンスリンクの定義）の書き直しを doc-link に任せ、結果を伝える。title の無い定義への title の記入と、文書の移動・見出しの改名で古くなったパスとフラグメントの直しが行われる。
  索引の更新（/forge:update-db-specs・/forge:update-db-rules）から呼ばれるほか、文書の移動・見出しの改名の後に参照を直したいときに使う。
  トリガー: "参照を書き直す", "参照の title を書く", "リンクを直す", "update db links"
user-invocable: true
argument-hint: "specs | rules"
allowed-tools: Read, Bash, Skill
---

文書の置き場を求めて、参照の書き直しを doc-link に 1 回任せ、結果を伝える wrapper。

この SKILL は参照の書き直しの依頼と、結果の伝達のみを行う。自分では文書を書き換えない。**索引の作成・更新は行わない**
（`/forge:update-db-specs` / `/forge:update-db-rules` の責務）。親が依頼している他の作業を引き継いではならない。

> ❌ 自己再帰禁止: `Skill` ツールで自分自身や他の `/forge:*-db-*` SKILL を呼ばないこと（無限再帰）。
> 本 SKILL は索引の更新から呼ばれる側であり、索引の更新を呼ばない。

## 引数

参照を書き直す文書の category を 1 つ受け取る（`specs` か `rules`）。必須である。それ以外の値、または空のときは、
doc-link を呼ばず、受け付けないことを伝えて明示エラーで終了する。親の文脈から補わない。

## 書き換えるもの・書き換えないもの

書き換えるのは doc-link であり、起動を書き込みの承認とする。書き込みの前に利用者へ確認しない。

- **書き換えるもの**: リファレンスリンクの定義のうち、値が 1 つに決まるものだけである。title の無い定義への title、
  移動した文書への古いパス、改名した見出しへの古いフラグメント
- **書き換えないもの**: 既にある title、本文、見出し、リンクの表示名、インラインリンク。値が 1 つに決まらない参照は、
  書かずに、理由とともに返される

## Procedure

### Step 1: 対象を求める

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/doc_backend/prepare_index_input.py" {category} --project-root "${CLAUDE_PROJECT_DIR}" --no-format
```

| exit code | 動作                                                       |
| --------- | ---------------------------------------------------------- |
| 0         | JSON の `root_dirs` / `exclude` を Step 2 へ渡す           |
| 20        | 失敗。doc-link の SKILL を呼ばず、明示エラーとして終了する |

### Step 2: 書き直す

`Skill` ツールで `doc-link:update-links` を **1 回だけ** 呼ぶ:

```
/doc-link:update-links --key {category} --dirs-json '<root_dirs の JSON 配列>' --exclude-json '<exclude の JSON 配列>'
```

`exclude` が空の場合は `--exclude-json '[]'` を渡す。

doc-link が返した終了コードで分岐する:

| 終了コード | 動作                                                                                                                                              |
| ---------- | ------------------------------------------------------------------------------------------------------------------------------------------------- |
| 0          | 完了。Step 3 の内容を伝えて、成功として終了する。書かずに返された参照が残っていても、呼び出し元は索引の構築へ進んでよい                           |
| 3          | 一部を書けなかった。Step 3 の内容に、書けた範囲と、書けなかった文書と理由を加えて伝え、明示エラーとして終了する。呼び出し元は索引の構築へ進まない |
| それ以外   | doc-link が返した内容をそのまま示し、明示エラーとして終了する。Step 3 は行わない（明細を読まない）。呼び出し元は索引の構築へ進まない              |

doc-link の SKILL を起動できない場合（導入されていない等）は、足りない SKILL の名前（`doc-link:update-links`）を示し、
導入状態の確認を促して明示エラーとして終了する。他の手段で代替しない。

### Step 3: 結果を返す

件数は標準出力の `summary`、全件は `detail_path`（明細ファイル）にある。明細の件数が多いときは、一度に全部を読まず、
参照元の文書ごとに分けて読む。次を伝える:

- 書き直した定義の件数（`rewritten`）と、その文書の件数（`rewritten_documents`）
- 書かずに返された参照の件数（`returned`）と、理由ごとの内訳（`returned_by_reason`）。明細の `returned` から、
  参照元の文書・行・理由の一覧も示す。直し方は、参照元を読んで決める必要がある。一覧を利用者に示し、承認された分だけを
  直すものであることを添える（本 SKILL は直さない）
- 重複した定義（`duplicate_definitions`）があれば、明細から、その文書・行・ラベル
- 読めなかったもの（`failed_documents`・`unverified_links` など、`summary` が 0 でない件数を示すもの）があれば、明細から、その対象と理由
- doc-link が返した `problems`・`warnings`・`guidance`
- 書いた title は、参照先の今の内容の記録であり、参照元と内容が合っていることを確かめた印ではないこと（title を書いたとき）
- 参照元の文書を書き換えたこと（書き直した定義があるとき）。索引の構築より前に本 SKILL を実行していなければ、索引は古くなっている
