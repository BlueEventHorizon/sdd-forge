---
name: update-db-specs
description: |
  要件定義書・設計書の追加・改訂後に検索インデックスを最新化する。
  新しい仕様文書を /forge:query-db-specs で検索可能にしたいときに実行する。
  トリガー: "仕様検索インデックス更新", "仕様検索インデックス再構築", "設計書インデックス更新"
user-invocable: true
argument-hint: ""
allowed-tools: Read, Bash, Skill
---

仕様文書（category `specs`）の検索インデックスを、doc-link で最新化する wrapper。

この SKILL は、仕様検索インデックスの更新と、更新の後に、見直しが要る設計を調べて伝えることだけを行う。
要件定義書・設計書の見直しや移行そのものは行わない。親が依頼している他の作業を引き継いではならない。

この SKILL は引数を受け付けない。`$ARGUMENTS` が空でないときは、引数を受け付けないことを伝えて終了する
（廃止した `--backend` の指定を含む。黙って無視しない）。

検索基盤（doc-db か ToC）は doc-link が選ぶ。本 SKILL は選ばず、どちらが使われたかで処理を分けない。

> ❌ 自己再帰禁止: `Skill` ツールで自分自身や他の `/forge:*-db-*` 抽象 SKILL を呼ばないこと（無限再帰）。
> 例外は Step 3 の `/forge:update-db-links` だけである（索引の更新から参照の保守への一方向であり、`update-db-links` は索引の更新を呼ばないので循環しない）

## Procedure

### Step 1: 索引入力を準備する

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/prepare_index_input.py"
```

dprint 適用（索引作成前フォーマット）と、`.doc_structure.yaml` からの `root_dirs` / `exclude` の解決を行う。
exit code だけで分岐する:

| exit code | 動作                                                           |
| --------- | -------------------------------------------------------------- |
| 0         | JSON の `root_dirs` / `exclude` を Step 2・Step 4 へ渡す       |
| 20        | 準備失敗。doc-link の SKILL を呼ばず、明示エラーとして終了する |

dprint によりファイル内容が変わった場合、変更は作業ツリーに残る（後続の commit がそのまま対象に含める）。

### Step 2: DLID を付与する

doc-link は、DLID（文書 ID とセクション ID）の無い文書を索引に入れない。索引の構築の前に、
`Skill` ツールで `doc-link:embed-dlid` を **1 回だけ** 呼ぶ:

```
/doc-link:embed-dlid --key specs --dirs-json '<root_dirs の JSON 配列>' --exclude-json '<exclude の JSON 配列>'
```

`exclude` が空の場合は `--exclude-json '[]'` を渡す。

- **対象文書の frontmatter と見出しの行末に DLID が書き込まれる。** 書き込みの前に承認を求めない
  （DLID の無い箇所が無ければ、何も書き込まれない）。変更は作業ツリーに残る
- 同じ DLID が複数の箇所にあるときだけ、doc-link が原本を利用者に確認する。その確認には手を加えない
- doc-link が、利用者に確認できない文脈のため、確認の質問と選択肢を返して終えた場合は、DLID を付与していない。
  成功として扱わず、Step 3 以降へ進まない。質問と選択肢をそのまま呼び出し元へ返して終了する
- doc-link の SKILL を起動できない場合（導入されていない等）は、導入状態の確認を促して明示エラーとして終了する。他の手段で代替しない
- 書き込めなかった文書がある、または doc-link が失敗を返した場合は、Step 3 以降へ進まず、
  doc-link が返した内容を添えて明示エラーとして終了する

### Step 3: 参照を書き直す

`Skill` ツールで `/forge:update-db-links` を、引数 `specs` で **1 回だけ** 呼ぶ。title の無いリンクの定義に、
参照先の識別子と内容の記録が書き込まれ、文書の移動・見出しの改名で古くなったパスとフラグメントが直される。
書き込みの前に承認を求めない。変更は作業ツリーに残る。

リンクの定義は文書の中身なので、索引の構築（Step 4）より前に書き直す。後に書き直すと、索引が構築した直後に古くなる。

- 明示エラーで終わった場合（一部だけ書けなかった場合を含む）は、Step 4 以降へ進まず、その内容を添えて明示エラーとして終了する
- 書かずに返された参照は、索引の構築を妨げない。Step 7 で伝える

### Step 4: 索引を構築する

`Skill` ツールで `doc-link:index-docs` を **1 回だけ** 呼ぶ（Step 2 と同じ対象指定）:

```
/doc-link:index-docs --key specs --dirs-json '<root_dirs の JSON 配列>' --exclude-json '<exclude の JSON 配列>'
```

`doc-link:index-docs` の完了報告（確定した版・生成した文書・除外した文書・参照検査の結果等）は
構造変換せず親へ返す。検索基盤の切り替えが返されたときは、その通知文を利用者へそのまま伝える
（理由・原因・影響を書き足さず、言い換えない）。構築が失敗した場合は、明示エラーとして終了する。他の手段で代替しない。
doc-link が、利用者に確認できない文脈のため、確認の質問と選択肢を返して終えた場合は、索引を更新していない。
成功として扱わず、質問と選択肢をそのまま呼び出し元へ返して終了する。

### Step 5: 文書の無い置き場・除外した置き場を、問題と分けて伝える

`doc-link:embed-dlid` と `doc-link:index-docs` は、渡した対象指定のうち、一致するものが無かった指定を
`reason: no_match` で、除外指定に当たった指定を `reason: excluded` で、`problems` に返す。
このうち `path` が Step 1 の `root_dirs` のいずれかと同じもの（末尾の `/` の有無は無視する）は、
`.doc_structure.yaml` が宣言した置き場である。

- `no_match`: まだ文書が置かれていない置き場である。宣言は置き場の実在を求めないので、失敗でも、対処の要る問題でもない
- `excluded`: 宣言した置き場が、同じ宣言の除外指定（Step 1 の `exclude`）に当たっている。意図した宣言であり、
  失敗でも、対処の要る問題でもない（置き場を種別の解決のために宣言しつつ、索引からは除く場合など）

- 該当するものは、問題として伝えず、Step 7 で「宣言済みで文書の無い置き場」「宣言済みで除外した置き場」として伝える
- 該当しない `problems` は、そのまま問題として伝える
- 判定には doc-link が返した値を使う。置き場の実在を自分で調べて、渡す対象指定から外さない
  （対象の展開は doc-link が行う。forge が外すと、実在する置き場の文書が索引から落ちうる）

### Step 6: 見直しが要る設計を調べる

要件が変わった後に見直す設計を、利用者に伝えるために調べる。要件と設計の対応は、設計書の充足の宣言
（設計の節が満たす要件の節を並べた、表示されない記述）が持ち、対応ごとに、確認の記録（両方の節を読み、
満たすことを確かめたという記録）が付く。ここでは調べるだけで、宣言も記録も書き換えない。

1. 調べる文書を書き出す

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/plan/trace_links.py" documents \
     --output ".temp/forge/update-db-specs/documents-${CLAUDE_SESSION_ID}.json"
   ```

2. `Skill` ツールで `/doc-link:check-satisfies --documents-file ".temp/forge/update-db-specs/documents-${CLAUDE_SESSION_ID}.json"` を呼ぶ
3. `Skill` ツールで `/doc-link:list-sections --documents-file ".temp/forge/update-db-specs/documents-${CLAUDE_SESSION_ID}.json"` を呼ぶ
4. 2 と 3 が返した `detail_path` を渡して判定する

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/plan/trace_links.py" report --all \
     --documents-file ".temp/forge/update-db-specs/documents-${CLAUDE_SESSION_ID}.json" \
     --satisfies "{2 の detail_path}" --sections "{3 の detail_path}"
   ```

渡した 3 つのファイルは、成功すると script が消し、失敗すると残る。

- 終了コード 0: `reviews` と `migration_required` を Step 7 で伝える。漏れの項目は、ここでは使わない
- 途中で失敗した（1・4 の終了コードが 0 以外、2・3 の照会の失敗）: この Step の残りを行わず、失敗の内容を
  Step 7 で伝える。**索引の更新は終わっているので、成功のままとする**
- 2・3 の SKILL を起動できない: 同じく残りを行わず、足りない SKILL の名前と、導入状態の確認を促す内容を Step 7 で伝える。
  ほかの手段で対応を調べて補わない

### Step 7: 結果の通知

結果の報告に次を含める:

- doc-link が検索基盤の切り替えを返した場合: その通知文
- DLID を書き込んだ場合: 書き込んだ文書と件数（`doc-link:embed-dlid` が返した値）
- 宣言済みで文書の無い置き場、宣言済みで除外した置き場があった場合（Step 5）: その置き場。
  宣言の書き間違いでなければ、対処は要らない
- `doc-link:embed-dlid`・`doc-link:index-docs` のどちらかが文書スコープの変更（`scope_changed`）を返した場合（`null` でないとき）: `before`・`after` と警告の文を、
  そのまま利用者へ伝える。このキーの索引が新しい範囲と合わなくなりうる（再構築が要りうる）ことを添える。
  意図した変更かは、利用者が決める
- 参照の書き直しの結果（Step 3 の `/forge:update-db-links` が伝えた内容）: 書き直した件数、書かずに返された参照と理由、
  重複した定義、読めなかったもの、doc-link の案内
- 見直す対応（Step 6 の `reviews`）があった場合: 設計の節と要件の節（見出しとパス）を、理由で分けて示す
  - `changed`（確かめた後に要件が変わった）: 設計の節が今の要件を満たしているかの見直しが要る
  - `unconfirmed`（未確認の対応。宣言にあるが、確認の記録が無い）: 移行が終わっていない。`/forge:migrate-satisfies` を示す
- 移行が要る設計書（Step 6 の `migration_required`。要件の節の識別子が本文に直接書かれたまま残るもの）があった場合:
  対象の設計書と `/forge:migrate-satisfies` を示す
- Step 6 が失敗した場合: 索引の更新は成功したことと、見直しが要る設計を調べられなかったこと、失敗の内容
- 処理を完了できない場合: 失敗理由（doc-link が返した内容）

## Notes

- **desired-state**: 対象一覧は `.doc_structure.yaml` の specs 設定が正である。`--dirs-json` / `--exclude-json` が
  ToC 識別キー `specs` の完全な desired state となり、含まれない文書は索引から切り離される。
- dprint の適用は準備 CLI（Step 1）に含まれる。
- 索引と管理状態は、プロジェクトルートの `.doc-link/` に置かれる（doc-link が管理）。
  **`.doc-link/` と DLID の入った文書は git で追跡し、文書の変更と同じコミットに入れる。** 追跡しないと、
  clone した側には DLID だけがあって索引が無い状態になる。
