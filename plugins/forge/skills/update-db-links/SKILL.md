---
name: update-db-links
description: |
  文書の参照（リファレンスリンク）を doc-link で検査し、title の無いリンクへの記録の記入、アンカーの不一致の修正、表示名の節番号の修正を行う。
  索引の更新（/forge:update-db-specs・/forge:update-db-rules）から呼ばれるほか、文書を直した後に参照を確かめたいときに使う。
  トリガー: "参照の title を書く", "リンクを検査", "update db links"
user-invocable: true
argument-hint: "specs | rules"
allowed-tools: Read, Bash, Skill
---

文書の参照を doc-link で検査し、判断の要らないリンクの書き直し（title の記入・アンカーの修正・表示名の節番号の修正）を行う wrapper。

この SKILL は参照の検査と、判断の要らないリンクの書き直しのみを行う。**索引の作成・更新は行わない**
（`/forge:update-db-specs` / `/forge:update-db-rules` の責務）。親が依頼している他の作業を引き継いではならない。

> ❌ 自己再帰禁止: `Skill` ツールで自分自身や他の `/forge:*-db-*` SKILL を呼ばないこと（無限再帰）。
> 本 SKILL は索引の更新から呼ばれる側であり、索引の更新を呼ばない。

## 引数

検査する文書の category を 1 つ受け取る（`specs` か `rules`）。必須である。それ以外の値、または空のときは、
doc-link を呼ばず、受け付けないことを伝えて明示エラーで終了する。親の文脈から補わない。

## 書き換えるもの・書き換えないもの

値はどれも doc-link か文書の現物が決めており、判断が要らないので、利用者に確認せずに書く。

- **title の無いリンクの定義に title を書く**: doc-link が示した title（参照先の内容の記録と識別子）を書く。
  フラグメントが、見出しに識別子を付ける前のアンカーのままのものは、doc-link が示した現在のアンカーへ一緒に直す
- **アンカーの不一致を直す**: title を持つリンクで、見出しの番号や文言が変わってアンカーが合わなくなったものを、
  doc-link が示した現在のアンカーへ直す。指し先の節は title の識別子で確定している
- **表示名の節番号を直す**: アンカーを直したリンクのうち、ラベルが節の識別子で、表示名が `… §{番号}` の形のものは、
  番号を、指し先の見出しの今の番号へ書き直す。見出しの番号はアンカーに入るので、番号が変われば必ずアンカーの
  不一致として検出される。全文書を走査しない
- **書き換えない:** 既にある title（参照先が変わって記録が古いものを含む）。インラインリンク、パスの不一致、
  参照先が見つからないもの。いずれも、参照元を読んで判断する必要があるため、件数と一覧を報告するだけにする

## Procedure

### Step 1: 対象を求める

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/doc_backend/prepare_index_input.py" {category} --project-root "${CLAUDE_PROJECT_DIR}" --no-format
```

| exit code | 動作                                                       |
| --------- | ---------------------------------------------------------- |
| 0         | JSON の `root_dirs` / `exclude` を Step 2 へ渡す           |
| 20        | 失敗。doc-link の SKILL を呼ばず、明示エラーとして終了する |

### Step 2: 参照を検査する

`Skill` ツールで `doc-link:check-links` を **1 回だけ** 呼ぶ:

```
/doc-link:check-links --key {category} --dirs-json '<root_dirs の JSON 配列>' --exclude-json '<exclude の JSON 配列>'
```

`exclude` が空の場合は `--exclude-json '[]'` を渡す。

- doc-link の SKILL を起動できない場合（導入されていない等）は、導入状態の確認を促して明示エラーとして終了する。他の手段で代替しない
- 検査が失敗した場合は、doc-link が返した内容を添えて明示エラーとして終了する
- 返った `detail_path`（検出事項の明細ファイル）を Step 3 へ渡す。検出事項が 0 件なら Step 3 を省き、Step 4 へ進む

### Step 3: 書き直す

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/apply_link_titles.py" --project-root "${CLAUDE_PROJECT_DIR}" --detail "{detail_path}"
```

- 終了コード 0: 標準出力の `written`・`anchors_fixed`・`display_numbers_updated`・`skipped`・`other_findings` を Step 4 で報告する
- 終了コード 1: 標準出力の `errors` を添えて明示エラーとして終了する

### Step 4: 結果を返す

- title を書いた定義の件数と、その文書（`written`）
- アンカーを直した定義（`anchors_fixed`）と、表示名の番号を直した箇所（`display_numbers_updated`）
- 書き換えなかったリンクと、その理由（`skipped`）
- それ以外の検出事項の、種類ごとの件数（`other_findings`）。参照元を読んで直す必要がある。直し方は doc-link の check-links の案内に従う
- doc-link が返した `problems` と `warnings`
- 参照元の文書を書き換えたこと。索引の構築より前に本 SKILL を実行していなければ、索引は古くなっている
