---
doc_link_id: DLID-5k6jt9qvf60d
---

# DES-057 doc-link 文書検索 wrapper 設計書 DLID-dc3wh98gayjp

## 1. 概要 DLID-xmjtkac0qmmj

6 つの文書検索 wrapper（`query-db-rules`、`query-db-specs`、`update-db-rules`、`update-db-specs`、`update-db-links`、`resolve-db-ids`）は、doc-link の SKILL だけを呼んで検索・索引更新・参照の保守・識別子の解決を行う。
検索基盤（doc-db か ToC）の選択と切り替えは doc-link が所有する。forge は、backend の順序も、可用性の判定も、doc-db との通信も持たない。

## 2. 設計方針 DLID-g63kfqf53cbt

### 2.1 forge は検索基盤を知らない DLID-0y9pbwa6a15w

<!-- satisfies: DLID-5m3c34j2p6sv(93a61c) DLID-77bkj6jbsh7m(a10f67) DLID-7h6e81ef5108(596df0) -->

forge の wrapper が見るのは、doc-link が公開している結果の種類だけである。doc-link の script の出力の項目名や文面に依存しない。

- doc-link が検索基盤を決める。決める材料は、doc-link の設定（`.doc-link/config.json`）と、doc-db への接続の可否である
- doc-link が利用者へ確認すること（doc-db の起動の可否、索引の再構築の要否）は、doc-link が行う。wrapper はその確認に手を加えない
- doc-link が検索基盤の切り替え、索引の鮮度、結果が上位の件数に限られることを通知として返したとき、wrapper はそれを利用者へそのまま伝える。理由・原因・影響を書き足さず、言い換えない
- wrapper は、どの検索基盤が使われたかによって、処理を分けない

この方針により、検索基盤が増減しても、doc-link の側の変更で済み、forge は変わらない。

### 2.2 doc-link の可用性は、起動できるかだけで決まる DLID-yq768xtzc2j6

wrapper は、doc-link の可用性を事前に判定する処理を持たない。doc-link の SKILL を起動できなければ、導入状態の確認を促して明示エラーとし、他の手段で代替しない。

#### バージョンを判定に使わない [CRITICAL] DLID-v5knsbhqryrz

<!-- satisfies: DLID-6nj2v200fmvv(812ab0) -->

**doc-link のバージョンを条件にしない。特定の SKILL の有無からバージョンを推測しない。** 「どの版で何が入ったか」は doc-link 側のリリース履歴であり、forge の設計が抱える情報ではない。

### 2.3 設定の廃止 DLID-s1kgjnv5dn9t

<!-- satisfies: DLID-5m3c34j2p6sv(93a61c) DLID-0yq52qcna3hd(68c955) -->

`.claude/.forge.yaml` の `doc_backend` セクションと、それを解決する処理は持たない。

- `.claude/.forge.yaml` 全体が [DES-061][des-061] の対応する YAML サブセットの範囲内なら、残っている `doc_backend` は未知のセクションとして無視され、指定は効果を持たない。`doc_backend` 内にサブセット外の構文があれば、設定ファイル全体の解析が失敗する
- `forge_settings.py` はレビュー実行主体の解決が使うため残る。変わるのは、`doc_backend` を読む利用側が無くなることだけである

### 2.4 ToC への固定は、forge が書かず、案内する DLID-yf6pp0pcdgsv

<!-- satisfies: DLID-h379g03ajenq(a7b15e) -->

検索で取りこぼしを出さないことは規約である。doc-link が doc-db を使うと、結果は上位の件数に限られる。ToC に固定するには、利用者が doc-link の設定の入口（`doc-link:config-backend`）で `toc` を設定する。

forge は、この設定ファイルを書かない。書くと、doc-link の内部の書式に依存し、書式の変更で壊れるためである。
利用者向けの README が、その入口を使う手順を案内する。

## 3. アーキテクチャ DLID-kwfzbrhnj8yd

### 3.1 コンポーネント図 DLID-at8e7cfamfj3

```mermaid
flowchart LR
    Caller[呼び出し元]
    QuerySkill[query-db-* SKILL]
    UpdateSkill[update-db-* SKILL]
    ResolveSkill[resolve-db-ids SKILL]
    LinksSkill[update-db-links SKILL]
    Titles[apply_link_titles.py]
    LinkCheck[doc-link check-links]
    Locate[locate_resolved_ids.py]
    Sections[markdown_sections.py]
    LinkResolve[doc-link resolve-dlid]
    PrepareWrapper[index 準備固有 wrapper]
    Prepare[prepare_index_input.py]
    Format[format_link_result.py]
    LinkQuery[doc-link query-docs]
    LinkEmbed[doc-link embed-dlid]
    LinkIndex[doc-link index-docs]
    Config[doc_structure]

    Caller --> QuerySkill
    Caller --> UpdateSkill
    Caller --> ResolveSkill
    ResolveSkill --> LinkResolve
    ResolveSkill --> Locate
    Locate --> Sections
    QuerySkill --> LinkQuery
    QuerySkill --> Format
    QuerySkill -->|未整備時| UpdateSkill
    UpdateSkill --> PrepareWrapper
    UpdateSkill --> LinkEmbed
    UpdateSkill --> LinksSkill
    LinksSkill --> Prepare
    LinksSkill --> LinkCheck
    LinksSkill --> Titles
    UpdateSkill --> LinkIndex
    PrepareWrapper --> Prepare
    Prepare --> Config
```

`query-db-*` から `update-db-*` への辺は、未整備時の索引整備を委譲する経路である（§4.4）。索引を整備する手順は `update-db-*` 側だけが持ち、`query-db-*` は索引入力の準備の wrapper を持たない。
SKILL 間の依存は `query-db-* → update-db-*` と `update-db-specs` / `update-db-rules` → `update-db-links` の一方向に限る。`update-db-*` から `query-db-*` を呼ばず、`update-db-links` は索引の更新を呼ばないため循環しない。

依存方向は `SKILL.md → SKILL 固有 wrapper → 共有 script → 設定` の一方向とする。共有 script から SKILL や SKILL 固有 wrapper を呼ばない。
CLI エントリ script（`prepare_index_input.py` / `format_link_result.py`）は互いを呼び出さない。

### 3.2 モジュール一覧 DLID-nhftacn954zk

| モジュール                                     | 責務                                                                 | 依存                         |
| ---------------------------------------------- | -------------------------------------------------------------------- | ---------------------------- |
| 各 `query-db-*/SKILL.md`                       | doc-link の検索の呼び出し、応答の扱い、未整備時の承認と委譲、通知    | doc-link、`update-db-*`      |
| 各 `update-db-*/SKILL.md`                      | 索引入力の準備、DLID の付与、索引の構築、通知                        | doc-link                     |
| `update-db-*/scripts/prepare_index_input.py`   | category を固定し、引数なしで索引入力準備 CLI を呼ぶ                 | 共有の準備 CLI               |
| `scripts/doc_backend/prepare_index_input.py`   | dprint 適用と、doc-link 用の dirs / exclude の解決                   | dprint runner、doc-structure |
| `scripts/doc_backend/format_link_result.py`    | 検索結果から、実在しない文書を除いて、DLID で返す出力形式を構築する  | Python 標準ライブラリ        |
| `resolve-db-ids/SKILL.md`                      | doc-link の識別子の解決の呼び出し、解決結果の受け渡し、通知          | doc-link                     |
| `scripts/doc_backend/locate_resolved_ids.py`   | 解決結果の検査と、文書の中の行の範囲の付与、結果の置き場への公開     | markdown sections            |
| `scripts/markdown_sections.py`                 | 見出しと節の範囲・見出しの行末の識別子の判定（コードブロックを除く） | Python 標準ライブラリ        |
| `update-db-links/SKILL.md`                     | doc-link の参照検査の呼び出し、title の記入、通知                    | doc-link、準備 CLI           |
| `update-db-links/scripts/apply_link_titles.py` | 参照検査の明細から、title の無い定義に title を書く                  | markdown sections            |

`format_link_result.py` は category に依らず、複数の SKILL が同じ処理を使う共通 script なので、SKILL 固有 wrapper を挟まず SKILL から直接呼ぶ。

見出しの行末の識別子の判定は、`markdown_sections.py` の 1 か所だけに置く。`apply_link_titles.py`（§3.4）・`review/append_result.py`・`plan/trace_links.py` は、それを使う。

共有 script は `plugins/forge/scripts/doc_backend/` に置く。ディレクトリ名は、検索 backend が複数あった時代の名前のまま変えない。名前を変えると、この置き場を参照する他の設計・lint・テストも動き、得られる利益より影響が大きいためである。
forge 内に、doc-link の索引を探索する script や、索引の生成日時を比較する script は置かない。

### 3.3 識別子の解決 dl-0sxvn7

<!-- satisfies: dl-yyhwf3(199b12) -->

`resolve-db-ids` は、doc-link の `resolve-dlid` を 1 回だけ呼び、その結果（DLID ごとの状態・種類・記録されたパス・見出し）を、返された値のまま `locate_resolved_ids.py` へ標準入力で渡す。`locate_resolved_ids.py` は、解決済みの DLID ごとに、記録されたパスの文書で見出しと完全に一致する見出しがちょうど 1 つあることを確かめ、行の範囲を付ける。

結果の返し方は 2 つある。呼び出し側が、`resolve-db-ids` の引数の先頭の `--inline` で選ぶ。

| 返し方          | 動作                                                                              | 使う場面                                                                                        |
| --------------- | --------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------- |
| `--inline` なし | 結果を置き場（`.temp/forge/resolve-db-ids/`）へ公開し、そのパスを返す             | 結果のファイルを、後続の script に渡すとき                                                      |
| `--inline` あり | 結果（DLID ごとの位置と、確かめられなかったものの一覧）を、標準出力でその場に返す | 呼んだ主体がその場で読むとき。結果のファイルを削除する手段を持たない主体（Agent）はこちらを使う |

- **解決結果の検査は `locate_resolved_ids.py` の 1 か所だけで行う。** 結果を読む側（`start-implement` の必読収集）は、もう一度は検査しない
- 見出しの判定は、`review/append_result.py` と同じ共通部品 `markdown_sections.py` を使う。見出しの判定を 2 か所に持たない
- 解決できなかった DLID は、記録されたパスの外を探さず、そのとおり返す

### 3.4 参照の title の記入 dl-tetrc9

<!-- satisfies: dl-s4ksjn(596571) -->

`update-db-links` は、準備 CLI（`--no-format`）で category の対象を求め、doc-link の `check-links` を 1 回だけ呼ぶ。返った明細ファイルを `apply_link_titles.py` が読み、判断の要らない書き直しだけを行う。

- title を持たないリンクの定義に、doc-link が示した title を書く
- title を持つリンクのアンカーの不一致（`fragment_mismatch`）を、doc-link が示した現在のアンカーへ直す
- アンカーを直したリンクのうち、ラベルが節の識別子のものについて、参照元の文書の、そのラベルの表示名の `§{番号}` を、指し先の見出し（明細の `resolved_path` の文書で、行末がその識別子の見出し）の今の番号へ書き直す。見出しの番号はアンカーに入るので、番号が変われば必ずアンカーの不一致として検出される。全文書は走査しない。見出しに番号が無ければ書き直さない

- 書き換えの可否は script が決める。明細の行が明細の対象を指す定義で、doc-link が値を示しているときだけ書く。AI は値を組み立てない
- 既にある title は書き換えない。記録が古い title の更新は、参照元を読んで判断する作業（doc-link の `check-impact` の後の工程）であり、本 SKILL の責務ではない
- `update-db-*` は、DLID の付与（§5）の後、索引の構築の前に呼ぶ。参照先の節の識別子が付いてからでないと title の値が決まらず、索引の構築の後に書くと索引が古くなる

## 4. query 処理設計 DLID-zgqk7b1h55he

### 4.1 呼び出し DLID-50yw6mv11h2t

<!-- satisfies: DLID-0s750xdjzg2m(ba426d) -->

query は `doc-link:query-docs` を 1 回呼ぶ。渡すのは ToC 識別キー（category の `rules` または `specs`）と検索のタスクだけである。対象指定は渡さない。doc-link は、索引を構築したときの対象指定を保存しており、それを使う。

**query wrapper は索引を整備する手順を持たない**。索引の維持は `update-db-*`（§5）の責務である。

検索のタスクは必須である。SKILL は、`doc-link:query-docs` を呼ぶ前に、引数が空、または空白だけでないことを確かめる。空のときは、doc-link を呼ばず、検索のタスクが無いことを伝えて明示エラーとする。doc-link は空文字（`""`）だけを空と判定するため、SKILL が展開した後の記号だけの値（`<>` など）は通る。通れば、意味のない検索のタスクで文書を読みに行き、無関係な一覧が成功として返る。この検査は doc-link に任せられない。

### 4.2 鮮度の検査は doc-link が行う DLID-k0jbtzckvzn7

doc-link は、検索の前に索引と現物の文書を照合する。古いときの扱いを、doc-link が利用者に確認し、再構築も doc-link が行う。wrapper は、この検査と確認に手を加えない。

この経路の再構築では、DLID の付与（§5）が走らない。DLID の無い新しい文書は索引に入らず、doc-link がその文書を報告する。索引に入れるには `update-db-*` を実行する。

#### 鮮度を推測で判定しない [MANDATORY] DLID-c4hwzwzmgq8n

<!-- satisfies: DLID-3twb17qrx0h3(da882d) -->

**forge は、索引が古いかどうかを推測しない。** 用いてよいのは、doc-link が行う現物との照合という事実だけである。次の 2 つを持たない。

- **経過時間による判定**: 索引が正しいかどうかは対象文書が変わったかどうかで決まり、前回生成からの経過時間では決まらない
- **wrapper が利用者に知らせずに索引を更新して鮮度を回復させる経路**: 古かった事実が消え、利用者は索引の更新漏れに気づけない

また、当該セッションでの文書変更を契機とする索引更新の確認も持たない。当該セッションの記憶で拾えるのは、そのセッションで自分が行った変更だけであり、他セッションの変更・利用者の直接編集・ブランチ切替を拾えない。同じことを、拾える側の doc-link が行う。

### 4.3 応答の扱い DLID-x2yyy7vdk5y6

<!-- satisfies: DLID-gtyprj256xxk(7ae1ad) DLID-77bkj6jbsh7m(a10f67) DLID-h379g03ajenq(a7b15e) DLID-dwmqgeyz4y0s(903b27) DLID-7h6e81ef5108(596df0) -->

SKILL は、`doc-link:query-docs` の応答を次の 4 つに分ける。

| 応答                                                             | 扱い                                                                                                    |
| ---------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------- |
| 検索結果（文書の一覧。0 件を含む）が返った                       | 成功。出力形式へ整えて返す（§4.5）。返った通知を利用者へ伝える                                          |
| 索引が未構築で、初回の構築が必要だと返った                       | 未整備。承認を得て、`update-db-*` に整備させる（§4.4）                                                  |
| 利用者に確認できない文脈のため、確認の質問と選択肢を返して終えた | 検索していない。結果として扱わず、質問と選択肢を、そのまま呼び出し元へ返して終える（更新側の扱いは §5） |
| 上のいずれでもない（検索できなかった・失敗した）                 | 障害。doc-link が返した内容を添えて明示エラーとし、他の手段で代替しない                                 |

**0 件は正しい結果である。** 0 件を受けて、検索対象の拡大・grep での代替を行わない。
3 番目は、検索を行っていないので、空の結果で代えてはならない。

返った通知のうち、wrapper が利用者へ伝えるのは次である。

- 検索基盤の切り替えの通知。そのまま伝える
- 索引の鮮度（最新か、古い可能性があるか）と、検索の前に再構築した事実
- 索引に入れなかった文書（DLID が無い新しい文書など）の報告。そのまま伝える（§4.2）
- 結果が上位の件数に限られ、取りこぼしうること
- 並びが関連度の順ではないこと

doc-link が返した結果の、`documents` の並びと関連の強弱は、doc-link が決める。wrapper は並べ替えず、絞らない。パスについての注意は伝えない。結果にパスを載せないためである（§4.5）。

### 4.4 未整備時の索引整備 DLID-3b5hjten57kb

doc-link が未構築と返した場合、SKILL は次の順に処理する。

1. `AskUserQuestion` で整備の承認を得る
2. 承認された場合のみ、`update-db-*` を Skill ツールで、引数を渡さずに起動する
3. 完了後に検索を 1 回だけ再実行し、通常の成功経路として結果を返す

承認が得られない場合は検索を行わず、未整備である事実を報告して終了する（失敗として扱わない）。整備が失敗した場合は検索せず、明示エラーとして終了する。再検索で再び未構築と返ったときは、整備を繰り返さず、明示エラーとして終了する。

**件数を数えて提示しない。** 索引される件数を決めるのは doc-link であり、forge が数えた値はその件数と一致する保証を持たない。承認は承認そのものだけを求める。

**索引を整備する手順を query 側に持たない。** 索引整備の入口を 2 つ持たない。

#### Agent / Bash を選べない理由 DLID-wkg96pvwhv6t

委譲先が SKILL であって Agent でも Bash でもないのは、次の 2 つが成立しないためである。

- **Agent を選べない**: `update-db-*` は doc-link の SKILL を起動し、`doc-link:index-docs` はさらに Agent を起動する。Agent の中から同じ連鎖を成立させられない
- **Bash を選べない**: Skill ツールの起動を伴うため、外部プロセスとして完結しない

渡す `args` は無い。親タスクの指示文・Issue 本文・差分を渡さないことが、継承型が `args` を現タスク本体と誤認する経路を断つ。

### 4.5 出力形式への変換 DLID-hf2cgt2ddzbz

<!-- satisfies: DLID-6096zax3y0yw(55d176) DLID-0s750xdjzg2m(ba426d) DLID-77bkj6jbsh7m(a10f67) -->

doc-link の検索結果（`documents`）は、文書ごとに、文書 ID・記録されたパス・関連の強弱（`yes` は関連する、`maybe` は判断がつかないが関連するかもしれない）・関連理由・関連するセクション（セクション ID と見出し）を持つ。SKILL は、`documents` を、返された値のまま、返された順で、`format_link_result.py` へ標準入力の JSON で渡す。0 件のときは、空の配列を渡す。位置引数は受け付けない。

この CLI が、記録されたパスに実在しない文書を除き、`Related documents:` 形式の文字列を決定論的に構築する。SKILL は形式を組み立てない。

```text
Related documents:

- <文書 ID> [yes] <関連理由>
  - <セクション ID> <見出し>
- <文書 ID> [maybe] <関連理由>
  - （セクションの指定なし）
```

- 文書とセクションを DLID で返す。パスは返さない。記録されたパスは、文書の実在の確認にだけ使う
- 関連の強弱とセクションは、doc-link が返した値のまま運ぶ。関連理由は、一覧の 1 行に収めるため、空白と改行の連なりを 1 つの空白にまとめる
- 「（セクションの指定なし）」は、doc-link がその文書のセクションを返さなかったことを表す
- 関連の強弱でもセクションの有無でも絞らず、並べ替えない
- CLI は、一覧の文字列のほかに、実在する文書ごとの文書 ID・関連の強弱・関連理由・セクションを、構造のまま返す

読む側は、読みたい文書 ID・セクション ID を `resolve-db-ids` に渡して、読む時点の文書のパスと行の範囲を得る（§3.3）。文書 ID は文書の全体、セクション ID はそのセクションの範囲になる。

実在しない文書が生じうるのは、索引が古いまま検索された場合である。除いた件数は通知する。実在確認は、記録されたパスの存在判定のみで行い、内容の読み取り・checksum 比較は行わない。絶対パスと、プロジェクトルートの外へ出るパスは、実在しないものとして除く。

### 4.6 母集団の件数を数えない [MANDATORY] DLID-tc234ysj0x9k

<!-- satisfies: DLID-ahpj1cfwhn6g(43e5b1) -->

**forge は対象文書の件数を数えない**。長さだけを取り出す用途であっても、`.doc_structure.yaml` から対象文書の一覧を解決して数える処理を、query 経路に置かない。
数えた値を「上限」として扱う設計は採らない。上限が成り立つのは doc-link の除外規則が減算のみである場合に限られ、それは doc-link の公開契約に無い。

件数が必要な場面では、doc-link が返した値だけを使う。DLID を書き込んだ件数の通知（§5）は、`doc-link:embed-dlid` が返した値を使う。

## 5. update 処理設計 DLID-k5s5ny1z97qm

update SKILL は引数を受け付けない。引数が渡されたとき（廃止した backend の指定を含む）は、黙って無視せず、受け付けないことを伝えて終了する（[REQ-014 後方互換性][DLID-0yq52qcna3hd]）。引数を受け付けるなら、廃止した指定が効かないまま実行される。

update SKILL は、次の順に処理する。

1. `prepare_index_input.py` で、dprint の適用と dirs / exclude の解決を行う
2. `doc-link:embed-dlid` を 1 回呼び、対象文書に DLID を付与する
3. `/forge:update-db-links` を category を渡して 1 回呼び、参照の title を書く（§3.4）
4. `doc-link:index-docs` を 1 回呼び、索引を構築する

title は文書の中身なので、3 は 4 より前に置く。後に置くと、索引が構築した直後に古くなる。3 が明示エラーで終わったときは、4 へ進まない。

2 と 4 には、1 で得た同じ対象指定（`--key {category}`・`--dirs-json`・`--exclude-json`）を渡す。`doc-link:index-docs` の完了報告は構造変換せず親へ返す。
`doc-link:index-docs` が、検索基盤の切り替えを返した場合は、その通知を利用者へそのまま伝える（§2.1）。

`doc-link:embed-dlid` または `doc-link:index-docs` が、利用者に確認できない文脈のため、確認の質問と選択肢を返して終えた場合、SKILL は、DLID の付与も索引の更新も済んでいないものとして扱う。成功として扱わず、後続の工程へ進まず、質問と選択肢をそのまま呼び出し元へ返して終了する。

索引入力準備 CLI は成功時に exit code `0` と `status=success`、dprint・設定解決・入力検証のいずれかが失敗した場合に exit code `20` と `status=operation_error` を返す。SKILL は exit code だけで後続へ進むかを選択し、準備失敗時は doc-link の SKILL を呼ばない。

### 宣言済みで文書の無い置き場・除外した置き場 DLID-p2rkqd870064

<!-- satisfies: DLID-ahpj1cfwhn6g(43e5b1) -->

doc-link は、渡した対象指定のうち、一致するものが無かった指定を問題（`no_match`）として、除外指定に当たった指定を問題（`excluded`）として返す。このうち 1 で得た `root_dirs` と同じものは、`.doc_structure.yaml` が宣言した置き場である。`no_match` は、まだ文書が置かれていない置き場であり、`excluded` は、同じ宣言の除外指定に当たった置き場である（置き場を種別の解決のために宣言しつつ、索引からは除く場合など）。
宣言は置き場の実在を求めず、除外は意図した宣言なので、SKILL はこれらを問題として伝えず、「宣言済みで文書の無い置き場」「宣言済みで除外した置き場」として分けて伝える。宣言の書き間違いも同じ欄に現れるため、利用者から見えなくはならない。

**forge は、置き場の実在を自分で判定して対象指定から外さない。** 一致の判定は対象の展開の一部であり、doc-link 側が所有する。forge が外すと、glob の解釈が食い違ったときに、実在する置き場の文書が索引から黙って落ちる。

### 文書スコープの変更<!-- dl-c5yt14 -->

`doc-link:embed-dlid` と `doc-link:index-docs` は、成功したときに渡した対象指定を、そのキーの文書スコープとして記録する。同じキーの記録を、既存と違う指定で置き換えたときは、どちらも `scope_changed`（変更前後の対象指定 `before`・`after` と、警告の文）を返す。置き換えが無いとき（初回の記録・同じ内容の記録）は `null` である。

SKILL は、どちらの呼び出しの戻り値であっても、`scope_changed` が `null` でなければ、`before`・`after` と警告の文をそのまま利用者へ伝え、このキーの索引が新しい範囲と合わなくなりうる（再構築が要りうる）ことを添える。意図した変更かは、利用者が決める。forge は、変更の是非を判定せず、記録を書き換えない。

### DLID の付与 DLID-7mkyn86tb1j6

<!-- satisfies: DLID-0ahk58mz1602(d44dce) DLID-77bkj6jbsh7m(a10f67) -->

doc-link は、DLID の無い文書を索引に入れない。そのため索引の構築の前に付与する。付与は対象文書（frontmatter の `doc_link_id` と、すべての見出しの行末）を書き換える。

- **書き込みの前に承認を求めない**。`doc-link:embed-dlid` は、起動を書き込みの承認として扱う
- DLID の無い箇所が無ければ、何も書き込まれない。毎回呼んでよい
- 同じ DLID が複数の箇所にあるときだけ、doc-link が原本を利用者に確認する。SKILL はその確認に手を加えない
- 書き込んだ文書と件数は、`doc-link:embed-dlid` が返した値を利用者へ通知する
- 書き込めなかった文書がある場合、または失敗が返った場合は、索引の構築へ進まず明示エラーとする。書き込めなかった文書が索引から黙って落ちるためである

### 処理の順序 DLID-z5gmqnxxa141

**整形は DLID の付与と索引の構築より前に行う。** 索引は構築した時点の文書の内容を記録するため、構築の後に整形でファイルが変われば、索引は現物と合わなくなる。この順序は準備 CLI が dprint を内包することで wrapper 経由の経路では自動的に保たれるが、**wrapper の外で整形を追加で走らせる場合は索引の構築より前に置く必要がある**。

### 索引の置き場と git DLID-8h8tp75jeqvd

<!-- satisfies: DLID-0ahk58mz1602(d44dce) -->

doc-link の索引と管理状態は、project root の `.doc-link/` に置かれる。`.doc-link/` と DLID の入った文書を git で追跡し、文書の変更と同じコミットに入れることは、[REQ-014 update の実行][DLID-0ahk58mz1602] が定める。update SKILL は、この運用を Notes に書いて利用者へ伝える。forge は commit を行わない。

## 6. ユースケース設計 DLID-hnf88yv5srje

### 6.1 query シーケンス DLID-qew19x68bd3r

```mermaid
sequenceDiagram
    actor Caller
    participant Skill as query-db-* SKILL
    participant Link as doc-link query-docs
    participant Update as update-db-* SKILL
    participant Format as format_link_result.py

    Caller->>Skill: query(task)
    Skill->>Link: query-docs
    Note over Link,Caller: 検索基盤の選択・doc-db の起動の確認・索引が古いときの再構築の確認は doc-link が行う
    alt 検索結果が返った
        Link-->>Skill: 文書の一覧と通知
        Skill->>Format: 検索結果の documents
        Format-->>Skill: Related documents と除外件数
        Skill-->>Caller: 通知 と result
    else 索引が未構築
        Link-->>Skill: 初回の構築が必要
        Skill->>Caller: 整備の承認を求める
        Caller-->>Skill: 承認（見送りなら未整備を報告して終了）
        Skill->>Update: 引数なしで起動
        Update-->>Skill: 整備完了（失敗なら明示エラー）
        Skill->>Link: query-docs 再実行
        Link-->>Skill: 文書の一覧と通知
        Skill->>Format: 検索結果の documents
        Format-->>Skill: Related documents と除外件数
        Skill-->>Caller: 整備の通知 と result
    else 利用者に確認できない文脈
        Link-->>Skill: 確認の質問と選択肢
        Skill-->>Caller: 質問と選択肢をそのまま返す（検索していない）
    end
```

### 6.2 update シーケンス DLID-p34qhvk0s57r

```mermaid
sequenceDiagram
    actor Caller
    participant Skill as update-db-* SKILL
    participant Prepare as prepare_index_input.py
    participant Link as doc-link

    Caller->>Skill: update
    Skill->>Prepare: dprint と dirs / exclude
    alt 準備成功
        Prepare-->>Skill: index args
        Skill->>Link: embed-dlid
        Link-->>Skill: 書き込んだ文書と件数（失敗なら明示エラー）
        Skill->>Skill: update-db-links（参照の title を書く）
        Skill->>Link: index-docs
        Link-->>Skill: index result と通知
        Skill-->>Caller: 書き込んだ件数 と result
    else 準備失敗
        Prepare-->>Skill: error
        Skill-->>Caller: 明示エラー
    end
```

## 7. エラーハンドリングと通知 DLID-0g8ysbjknq5p

<!-- satisfies: DLID-9gswy2tgms28(2510d0) DLID-mnfv8m3sawfg(0deed1) DLID-7h6e81ef5108(596df0) DLID-9zjt80f1secs(a003c4) DLID-dwmqgeyz4y0s(903b27) DLID-gtyprj256xxk(7ae1ad) DLID-77bkj6jbsh7m(a10f67) DLID-0yq52qcna3hd(68c955) -->

エラーの定義と分類（回復可能・回復不能）は、[error_classification_spec.md][error-classification-spec] に従う。下表は、本設計が回復の手段を持つ条件と、分類を誤りやすい条件を挙げる。表に無いエラーは回復不能として扱う。

| 条件                                           | 動作                                                                     |
| ---------------------------------------------- | ------------------------------------------------------------------------ |
| doc-link の SKILL を起動できない               | 導入状態の確認を促す明示エラー。代替しない                               |
| doc-link の索引が未構築                        | 承認を得て整備し、完了後に query を 1 回継続する（§4.4）                 |
| 索引整備を利用者が見送った                     | query を行わず、未整備の事実を報告して終了する。失敗としない             |
| 索引の整備が失敗した                           | query を呼ばず明示エラー                                                 |
| doc-link の検索・DLID の付与・索引の構築の失敗 | doc-link の失敗をそのまま返す。代替しない                                |
| doc-link が設定ファイルを受理できない          | doc-link が返したファイルと箇所を報告する。既定へ落ちない                |
| `update-db-*` に引数が渡された                 | 引数を受け付けないことを伝えて終了する。黙って無視しない（§5）           |
| `query-db-*` の検索のタスク（引数）が空        | doc-link を呼ばず、検索のタスクが無いことを伝える明示エラー（§4.1）      |
| doc-link が利用者への確認を返して終えた        | 検索・更新していない。質問と選択肢をそのまま呼び出し元へ返す（§4.3・§5） |
| 検索結果に実在しない文書が含まれた             | 該当する文書を除外し件数を通知する。成功として扱う（§4.5）               |
| doc-link の索引が現物と合っていない            | doc-link が再構築の要否を利用者に確認する。SKILL は鮮度を伝える          |

利用者向け通知は、doc-link が返した検索基盤の切り替え・索引の鮮度・結果が取りこぼしうること、索引の整備の有無、DLID を書き込んだ文書と件数、宣言済みで文書の無い置き場・除外した置き場、doc-link が返した文書スコープの変更（`scope_changed`）を含める。
完了までに時間を要する索引の整備の進行状況は、doc-link が利用者に届く形で出す。

## 8. 使用する既存コンポーネント DLID-k6nd1ndm97v1

| コンポーネント         | ファイルパス / 所在                                             | 用途                                          |
| ---------------------- | --------------------------------------------------------------- | --------------------------------------------- |
| 4 wrapper SKILL        | `plugins/forge/skills/{query,update}-db-{rules,specs}/SKILL.md` | 公開名を維持                                  |
| doc-structure resolver | `plugins/forge/scripts/doc_structure/resolve_doc_structure.py`  | rules / specs の対象解決を再利用              |
| dprint runner          | `plugins/forge/scripts/doc_structure/run_dprint_fmt.sh`         | doc-link の索引の構築前のフォーマットを再利用 |

既存 wrapper SKILL と doc-structure 資産は置換せず、縮小して使う。

## 9. テスト設計 DLID-7950b1egeqdj

### 9.1 単体テスト DLID-4tvqnx6kzkmm

| 対象                     | 検証項目                                                                                                                                                                                                                 |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `prepare_index_input.py` | dprint 失敗伝播、dirs / exclude 出力、設定エラー                                                                                                                                                                         |
| `format_link_result.py`  | 渡された順の維持、実在しない文書（絶対パス・root の外へ出るパスを含む）の除外と件数通知、0 件、`Related documents:` 形式、出力にパスが無いこと、関連の強弱・セクションをそのまま運ぶこと、入力の形の検査、位置引数の拒否 |
| `locate_resolved_ids.py` | 節・文書の行の範囲、見出しが無い・複数ある・読めない・root の外のときの扱い、未解決の通過、標準入力の形の検査、`--inline` の返し方                                                                                       |
| `apply_link_titles.py`   | title の無い定義への記入、アンカーの修正、既存の title・インラインリンク・判断の要る検出事項を書き換えないこと、明細の置き場と形の検査                                                                                   |
| `markdown_sections.py`   | 節の終わり（同位以上の見出し）、コードブロックの除外、最後の節、内側の同名の節の除外                                                                                                                                     |

時計、process、filesystem は差し替え可能な境界を設け、利用者の home 設定に依存しない。

### 9.2 wrapper テスト DLID-ax9hcb85vf31

各 SKILL 固有 wrapper について、category の固定値、stdout / stderr / exit code の契約を検証する。prepare wrapper が利用者入力を受理しないことを確認する。
次を静的に確認する（lint で行う）。

- `query-db-*` 配下に、索引入力の準備の wrapper が存在しないこと（索引整備の入口の二重化防止）
- `query-db-*` 配下に、対象文書数を数える wrapper が存在しないこと（母集団を所有しない件数を数えないため。§4.6）
- 必須の wrapper が担う backend のスキル（検索・DLID の付与・索引の構築・参照の検査）を、wrapper 以外が参照していないこと

### 9.3 doc-link 契約テスト DLID-4rjt23bwyejr

doc-link は外部 SKILL のため、forge 側では、wrapper の SKILL.md の記述を静的に検査する（script を実行しない検査であり、lint で行う）。契約テストは依拠する外部 I/F に対して書く。I/F の所有は提供側にあるため、契約が改訂された場合は固定点の更新とテストの追従を同じ変更で行う。

- query が `query-docs` だけを呼び、`embed-dlid`・`index-docs`・索引入力の準備の wrapper を呼ばないこと
- 未整備時は、承認 → `update-db-*` を引数なしで起動、の順になること
- 整備を見送った場合を失敗として扱わないこと。整備が失敗した場合に検索を続行しないこと
- wrapper の SKILL.md に、backend の順序・指定・可用性判定・doc-db との通信の記述が無いこと

forge のテストは doc-link の内部判断に依存させない。**索引の差分検出規則に結果が依存するテストを書かない。** 検索品質そのもの、索引の内部の配置は doc-link 側で評価し、forge では重複評価しない。

## 10. 完全性確認 DLID-j3aqsraf1arh

- 決着済み: forge が検索基盤を選ぶ設計から、doc-link に委ねる設計へ転換する。doc-link 0.2.0 が doc-db を含む検索基盤の切り替えを所有したため（それ以前の doc-link は ToC だけを扱っていた）、forge の選択と二重になるためである。判断と棄却した代替案は [ADR-093][adr-093] に記録した。
- 外部依存: doc-link の応答の種類は、doc-link の `query-docs` の公開契約に依拠する。契約が改訂された場合は、§4.3 と §9.3 を同じ変更で追従させる。
- 外部依存: doc-link の `query-docs` と `resolve-dlid` は、結果を標準出力にだけ返し、ファイルへ書く手段を持たない。そのため SKILL が、返った値を `format_link_result.py`・`locate_resolved_ids.py` の標準入力へ書き写す（§3.3・§4.5）。doc-link が結果をファイルで返すようになったら、パスを受け渡す形へ改める。

[adr-093]: ../../remove-doc-backend-switching/adr/ADR-093_remove_doc_backend_switching.md "7f377b4e5238 DLID-n5fcf1vc0fks"
[des-061]: ../../forge/design/DES-061_forge_settings_file_design.md "f5bb0efd64a1 DLID-6m16v4qqxjf4"
[error-classification-spec]: ../../../../plugins/forge/docs/error_classification_spec.md "1682df41eccc DLID-5ykqs19cdbks"
[DLID-0yq52qcna3hd]: ../requirements/REQ-014_doc_link_search_wrapper_spec.md#後方互換性-dlid-0yq52qcna3hd "68c955dce814 DLID-0yq52qcna3hd"
[DLID-0ahk58mz1602]: ../requirements/REQ-014_doc_link_search_wrapper_spec.md#update-の実行-dlid-0ahk58mz1602 "d44dce0f626b DLID-0ahk58mz1602"
