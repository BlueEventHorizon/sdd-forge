---
name: migrate-satisfies
description: |
  本文に要件の節の識別子を直接書いた既存の設計書を、充足の宣言（設計の節が満たす要件の節を並べた、表示されない記述）へ移し、要件と設計を読んで対応の抜けと誤りを直す。
  通常の運用では使わない。移行が要る設計書や未確認の対応が残っていると示されたときに使う。
  トリガー: "設計書を充足の宣言へ移す", "充足の宣言へ移行", "対応の抜けを補う", "migrate satisfies"
user-invocable: true
argument-hint: "[feature | --all]"
allowed-tools: Bash, Read, Write, Edit, Glob, Grep, Skill, AskUserQuestion
---

# /forge:migrate-satisfies

このスキルは、既存の設計書にある要件との対応を充足の宣言へ移し、その抜けと誤りを直すことのみを行う。親が依頼している他の作業を引き継いではならない。

> 自己呼び出しの禁止: `Skill` ツールで、このスキル自身を呼ばない。

## 用語

| 用語         | 意味                                                                                                        |
| ------------ | ----------------------------------------------------------------------------------------------------------- |
| 充足の宣言   | 設計の節の見出しの直後に置く、その節が満たす要件の節の識別子を並べた、表示されない記述                      |
| 確認の記録   | 設計の節が要件の節を満たすことを、両方を読んで確かめたという、対応ごとの記録                                |
| 未確認の対応 | 充足の宣言にあるが、確認の記録が無い対応                                                                    |
| 直書き       | 設計書の本文にそのまま書かれた、要件の節の識別子                                                            |
| 残る設計書   | 対象の設計書のうち、未確認の対応があるものと、充足の宣言を 1 つも持たないもの。まだ補っていない設計書である |

## 守ること [MANDATORY]

- **読んでいない対応に、確認の記録を付けない。** 記録を付けるのは `/doc-link:update-satisfies` の `confirm` だけとし、両方の節を読んで確かめた対応だけを渡す
- **`satisfies`（`--set`）を使わない。** 並べたものすべてに確認の記録が付き、未確認の対応まで確かめたことになるためである。宣言は `unconfirmed` で書く
- 宣言の行を手で書かない・手で直さない
- 要件定義書を変えない。設計の内容も変えない。本文で変えるのは、直書きを除くための文の直しだけである
- 止まるときは、理由と、どこまで終わったかを示す。渡したファイルは残す。ほかの手段で補わない

## コマンド構文

```
/forge:migrate-satisfies [feature | --all]
```

| 引数    | 内容                                                                                      |
| ------- | ----------------------------------------------------------------------------------------- |
| feature | 対象の Feature 名。その feature の設計書だけを移す                                        |
| `--all` | すべての設計書を移す。配置から feature が分からない設計書は、`--all` のときだけ対象になる |

引数が無いときは、AskUserQuestion で、1 つの feature か全体かを確かめる（feature なら、その名前も）。

以下の `{対象}` は、`--feature "{feature}"` か `--all` に置き換える。

---

## 照会の手順（共通）

要件と設計の対応と、直書きを調べる。**設計書を書き換えた後は、必ず 1 からやり直し、前の結果を使い回さない。**

1. 調べる文書を書き出す

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/plan/trace_links.py" documents \
     --output ".temp/forge/migrate-satisfies/documents-${CLAUDE_SESSION_ID}.json"
   ```

2. Skill ツールで `/doc-link:check-satisfies --documents-file ".temp/forge/migrate-satisfies/documents-${CLAUDE_SESSION_ID}.json"` を呼ぶ
3. Skill ツールで `/doc-link:list-sections --documents-file ".temp/forge/migrate-satisfies/documents-${CLAUDE_SESSION_ID}.json"` を呼ぶ

2 と 3 が返した `detail_path` を、次に呼ぶ script の `--satisfies` と `--sections` に渡す。渡した 3 つのファイルは、script が成功すると消し、失敗すると残る。

次の扱いは、このスキルのすべての手順に共通である。

- doc-link の SKILL を起動できない（使うのは `doc-link:check-satisfies`・`doc-link:list-sections`・`doc-link:read-sections`・`doc-link:update-satisfies`）: 足りない SKILL の名前を示し、導入状態の確認を促して止まる
- 照会が失敗した: 返された内容を示して止まる
- script の終了コードが 0 以外: `errors`（終了コード 2 では標準エラーの内容）を示して止まる。ただし、見出しに識別子が無いという誤りだけなら、`/forge:update-db-specs` を Skill ツールで実行して識別子を付けてから、照会をやり直す

---

## Step 1: 直書きを充足の宣言へ移す

### 1.1 書く対応を求める

「照会の手順」を行い、続けて実行する。

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/migrate_satisfies.py" requests {対象} \
  --documents-file ".temp/forge/migrate-satisfies/documents-${CLAUDE_SESSION_ID}.json" \
  --satisfies "{2 の detail_path}" --sections "{3 の detail_path}" \
  --output ".temp/forge/migrate-satisfies/requests-${CLAUDE_SESSION_ID}.json"
```

要件の節を指していない直書きや、識別子のある節の外にある直書きがあると、終了コード 1 で箇所が返る。設計書は変わっていない。箇所をすべて示し、直した後にもう一度起動すればやり直せることを伝えて止まる。正しい指し先を推測して直さない。

### 1.2 宣言を書く

- `moved` が 0: 書く対応は無い。`requests_file` を削除し、1.3 へ進む（宣言に移した後で止まり、直書きだけが残っていることがある）
- `moved` が 1 以上: Skill ツールで `/doc-link:update-satisfies --requests-file ".temp/forge/migrate-satisfies/requests-${CLAUDE_SESSION_ID}.json"` を **1 回だけ**呼ぶ。未確認の対応として書かれる。`moved` を、移した数として控える

書けたら、`requests_file` と、返された `detail_path` のファイルを削除して 1.3 へ進む。書けなかったときは、次のとおり止まり、1.3 へ進まない（直書きが残っているので、対応は失われない）。

- 設計書が索引の範囲（文書スコープ）に無いという誤り: `/forge:update-db-specs` の実行を利用者に促す
- そのほかの誤り・一部の文書に書けなかった: 返された理由と、書けた範囲を示す。原因を直してもう一度起動すれば、残りから続けられる

### 1.3 直書きを除く

「照会の手順」をもう一度行い、続けて実行する。

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/migrate_satisfies.py" remove {対象} \
  --documents-file ".temp/forge/migrate-satisfies/documents-${CLAUDE_SESSION_ID}.json" \
  --satisfies "{2 の detail_path}" --sections "{3 の detail_path}"
```

`removed`・`to_rewrite`・`not_moved` がすべて空か 0 なら、直書きは無い。Step 3 へ進む。

`not_moved`（それを含む節の宣言に無い直書き）が空でなければ、その設計書の本文は変わっていない。設計書と箇所、宣言に移っていないので除かなかったことを示して止まる。ほかの設計書から除いた数と、`to_rewrite` に残った箇所も示す。

---

## Step 2: 文を直す

1. `to_rewrite` の箇所（`path` の `line`。除いた後の行番号である）を開き、**文の意味を変えずに**、識別子（`dlid`）を除く
   - 識別子を主語や目的語にした文は、その要件の内容を表す言葉に置き換える。要件の中身に依拠する文なら、`${CLAUDE_PLUGIN_ROOT}/docs/design_method.md`「要件の参照」に従い、リファレンスリンクで指す
   - 要件と設計の対応だけを並べた表は、表ごと消す（表だけを説明する文や見出しの本文が空になるときは、それも合わせて直す）。対応は宣言が持つ
   - 同じ行に、コードやリンクの中の同じ識別子もあるときは、直書きの方だけを除く
   - 行が増減する直し方をするときは、同じ文書の下の箇所から直す
2. `git diff` で、変わった設計書の差分を読む。識別子を除いた跡に、空の項目・空の括弧・意味の通らない文が残っていれば直す。意味を変えずに直せない箇所は、利用者に示して止まる
3. 直書きが残っていないことを確かめる。変わった設計書のパスの JSON 配列を `Write` ツールで `.temp/forge/migrate-satisfies/changed-${CLAUDE_SESSION_ID}.json` に書き、Skill ツールで `/doc-link:list-sections --documents-file ".temp/forge/migrate-satisfies/changed-${CLAUDE_SESSION_ID}.json"` を呼ぶ。`summary` の `direct_mentions` が 0 でなければ、`detail_path` のファイルの `direct_mentions` が示す箇所を直し、もう一度呼ぶ。0 になったら、渡したファイルと `detail_path` のファイルを削除する

---

## Step 3: 補う範囲を示す

「照会の手順」を行い、続けて実行する。

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/plan/trace_links.py" report {対象} \
  --documents-file ".temp/forge/migrate-satisfies/documents-${CLAUDE_SESSION_ID}.json" \
  --satisfies "{2 の detail_path}" --sections "{3 の detail_path}"
```

`migration_required` が空でないとき:

- 対象の設計書が含まれる（直書きが残っている）: 設計書を示して止まる
- 別の feature の設計書だけである（対象の feature の要件を、本文で指している）: 漏れの項目は `null` になるが、止まらずに続ける。最後の報告で、その設計書と、その feature か `--all` での起動を案内する

残る設計書を、次から求める。

- 未確認の対応があるもの: `reviews` の `reason` が `unconfirmed` の `design_section` の `path`
- 充足の宣言を 1 つも持たないもの: `unsupported_design_sections` に節が載っていて、未確認の対応が無い設計書を開き、宣言の行が 1 つも無いことを見て決める。漏れの項目が `null` のときは、対象の設計書（置き場は、Skill ツールで `doc-structure` を、`args` を `dir-of doc_type=design feature={feature}` として呼んで得る）をすべて開いて決める

`reviews` に `reason` が `changed` のもの（確かめた後に要件が変わった対応）があれば、その設計の節も、その設計書を補うときに読んで確かめる。残る設計書に入らない設計書のものは、最後に報告する。

残る設計書が無ければ、Step 5 へ進む。あれば、次を示し、続けるかを AskUserQuestion で確かめる。

- 残る設計書の数と一覧
- 要件定義書と設計書をすべて読むので、設計書の数に応じた時間と費用がかかること
- 途中で止めても、終えた設計書は残りに入らず、もう一度起動すれば残りから続けられること

続けないときは、ここまでの結果（移した数・本文から除いた直書きの数・未確認のまま残る数・残る設計書）と、もう一度起動すれば残りから続けられることを報告し、「完了案内」を示して終える。

---

## Step 4: 補う

残る設計書を 1 件ずつ、次の 1〜5 をすべて終えてから、次の設計書へ進む。

1. **読む**: 設計書の全文と、その feature の要件定義書の全文を読む。宣言が別の feature の要件の節を指しているときは、その節も読む。feature が分からない設計書では、宣言が指す要件の節を持つ要件定義書を読む。宣言も無ければ、どの要件定義書の設計かを AskUserQuestion で確かめる。節の位置は、Skill ツールで `/doc-link:read-sections --dlids {識別子…} --paths-only` を呼んで得る。`unresolved` が 1 件でもあれば、理由を示して止まる。返された `detail_path` のファイルの `items` が示す `path` の `start_line` から `end_line` までを、元の文書で読み、読み終えたらそのファイルを削除する
2. **決める**: 子を持たない設計の節ごとに、満たす要件の節を決める。選ぶ基準は `${CLAUDE_PLUGIN_ROOT}/docs/design_method.md`「要件の参照」に従う
   - 対応ごとに、根拠になる文を、要件の節と設計の節の両方から挙げる。両方から挙げられない対応は、満たしていないか、確信が無い
   - 今の宣言のうち、満たしていないもの・触れているだけのものは外す。満たしているのに無いものは足す
   - 親の節にある対応は、実際に満たしている子の節へ移す。親の節には残さない
   - 要件のために書かれたはずの節が、どの要件を満たすかを言えないときは、宣言を作らず、漏れの候補として報告に載せる
3. **承認を得る**: 確信の無い対応（足すか外すかを決めきれないもの）があれば、設計の節・要件の節・両方の根拠の文・提案（足す・外す）と理由を一覧で示し、AskUserQuestion で承認を得る。承認されなかった提案は行わない。確信のある対応は、確認を求めない
4. **宣言を書く**: 並びが変わる節だけを書く。宣言は節ごとに全体が置き換わるので、残すものも並べる
   - 対応のある節: 要素が `section` と `unconfirmed`（要件の節の識別子の、並びの全体）を持つ JSON 配列を、`Write` ツールで `.temp/forge/migrate-satisfies/update-${CLAUDE_SESSION_ID}.json` に書き、Skill ツールで `/doc-link:update-satisfies --requests-file ".temp/forge/migrate-satisfies/update-${CLAUDE_SESSION_ID}.json"` を呼ぶ
   - 対応が無くなる節: Skill ツールで `/doc-link:update-satisfies --clear {設計の節の識別子…}` を呼ぶ（`unconfirmed` に空の並びは渡せない）
5. **確認の記録を付ける**: その設計書の最後に行う。要素が `section` と `confirm`（両方の節を読んで、満たすことを確かめた要件の節の識別子の配列）を持つ JSON 配列を `.temp/forge/migrate-satisfies/confirm-${CLAUDE_SESSION_ID}.json` に書き、Skill ツールで `/doc-link:update-satisfies --requests-file ".temp/forge/migrate-satisfies/confirm-${CLAUDE_SESSION_ID}.json"` を呼ぶ。利用者が承認した対応も、両方を読んでいれば渡す

足した数と外した数を、設計書ごとに控える（親から子へ移した対応は、どちらにも数えず、移した数として別に控える）。

4 と 5 で書けたら、渡したファイルと、返された `detail_path` のファイルを削除する。書けなかったときは、返された理由と、終わった設計書を示して止まる（索引の範囲に無いという誤りなら、`/forge:update-db-specs` の実行を促す）。終えた設計書の分は残る。

---

## Step 5: 結果を求めて報告する

Step 3 と同じ照会と `report` をもう一度行い、次を報告する。

- 移した対応の数（1.2 の `moved`）
- 補うときに足した数・外した数・親から子へ移した数
- 未確認のまま残る対応の数（`reviews` の `unconfirmed`）と、その設計書
- 残った漏れの候補と、その理由。`requirement_omissions`（どの設計の節にも満たされていない要件の節）と `unsupported_design_sections`（充足の宣言を持たない設計の節）を 1 件ずつ、要件と設計を読んで確かめ、次のどれかを書く
  - 概要・用語・全体像・テストなど、対応を持たないのが正しい節である
  - 基本要件（`design_method.md`「基本要件と基本設計」）であり、設計全体が満たしている
  - 対応する要件は無いが、妥当な設計である（`design_method.md`「要件の参照」の区別に従う）。根拠を書き、そのまま残す。要件の書き足しを案内しない
  - 要件の側が誤っている・古い（`design_method.md`「要件の参照」が挙げる点を確かめて判断する）。設計の漏れと分けて、根拠と直し方の案を書く。このスキルでは要件定義書を直さない
  - 要件が設計に落ちていない、または要件を捏造している設計である。このスキルでは直さず、`/forge:start-design` で設計を直すよう案内する
  - 宣言が抜けている。Step 4 の 2〜5 を、その設計書について行い、この Step をやり直す
- 確かめた後に要件が変わった対応（`reviews` の `changed`）が残っていれば、設計の節と要件の節
- `migration_required` に別の feature の設計書が残っていれば、その設計書と、その feature か `--all` での起動。このとき漏れの項目は `null` なので、漏れの候補は調べられていないことを伝える

### 完了案内

```
充足の宣言への移行を終えました:
  移した数: N 件 / 足した数: N 件 / 外した数: N 件 / 未確認: N 件

次のステップ:
  - 検索の索引の更新: /forge:update-db-specs（設計書の本文を変えたので、索引が古くなっています）
  - 差分を確かめて commit
```

本文を変えていないとき（直書きが無かったとき）は、索引の更新の行を省く。
