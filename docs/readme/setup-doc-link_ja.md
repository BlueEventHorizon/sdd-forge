# 文書検索のための doc-link の導入と設定

forge の文書検索のスキル（`/forge:query-db-rules` / `query-db-specs` / `update-db-rules` / `update-db-specs`）と、参照の title を書くスキル（`/forge:update-db-links`。索引の更新からも呼ばれる）と、計画書が設計の節や文書を指す DLID を解決するスキル（`resolve-db-ids`。他のスキルから呼ばれる）と、DLID を参照している箇所を求めて要件・設計・計画の漏れを調べるスキル（`find-db-referrers`。他のスキルから呼ばれる）は、doc-link を使う。doc-link は forge に含まれない。別に導入する。

doc-link がどう検索するかは、forge は選ばない（[検索方法を ToC に固定する](#検索方法を-toc-に固定する)を参照）。forge にその設定は無い。

## doc-link の導入

doc-link は外部プラグイン（[BlueEventHorizon/doc-link](https://github.com/BlueEventHorizon/doc-link)）である。文書に変わらない ID（DLID）を付けて索引を作り、意味で検索する。[uv](https://docs.astral.sh/uv/) が要る（Python と依存は uv が用意する）。

```
/plugin marketplace add BlueEventHorizon/doc-link
/plugin install doc-link@doc-link
```

forge は doc-link のバージョンを調べない。doc-link のスキルを起動できないときは、導入の確認を促して、エラーで止まる。

## 文書へ起きること

- **索引の更新（`/forge:update-db-rules` / `update-db-specs`）は、対象の文書に DLID を書き込む。** 書き込む場所は、frontmatter の `doc_link_id` と、すべての見出しの行末である。DLID の無い文書は索引に入らないためである。書き込みの前に確認は出ない。最初の更新では、対象の全文書に書き込まれる
- 索引と管理状態は、プロジェクトルートの `.doc-link/` に置かれる。**`.doc-link/` と DLID の入った文書は git で追跡し、文書の変更と同じコミットに入れる**
- 検索（`/forge:query-db-rules` / `query-db-specs`）は、索引が現物の文書と合っているかを検索の前に検査する。古いときは、再構築してから検索するか、既存の索引のまま検索するかを、doc-link が尋ねる

## 検索方法を ToC に固定する

doc-link の検索には、2 つの方法がある。doc-db（ローカルで稼働する文書検索サーバ）を通す方法と、doc-link が自分で作る ToC を使う方法である。どちらを使うかは、`.doc-link/config.json` というファイルと、doc-db に接続できるかで、doc-link が決める。

- doc-db を通す検索は、上位の結果だけを返すため、文書を取りこぼすことがある。取りこぼしうるときは、doc-link が結果にそのことを書き、forge はその通知をそのまま伝える
- ToC を使う検索は、対象の文書を担当に分け、各担当が文書を 1 件ずつ読んで、関連を判断する
- forge の文書検索は、取りこぼしを出さないことを目指す。doc-db を通す検索は上位の結果に限られるため、**プロジェクトを ToC に固定することを勧める**

固定するには、doc-link の設定のスキルを実行する。

```
/doc-link:config-backend --backend toc
```

引数なしで実行すると、現在の設定と、設定ファイルがあるかを表示するだけである。

- `--backend` には `toc` か `auto` を指定できる。設定ファイルが無いときは `auto` で、doc-db に接続できるときは doc-link が doc-db を使う
- doc-link は黙って既定へは落ちない。受理できない設定ファイルは、ファイルと場所を示すエラーで検索が止まる。設定のスキルも、そのファイルを上書きしない
- 設定のスキルは `.doc-link/config.json` を書く。`.doc-link/` の他のファイルと一緒にコミットする
- forge はこのファイルを書かない。書式の持ち主は doc-link である

## 旧 `doc_backend` の設定

以前の forge には、`.claude/.forge.yaml` の `doc_backend` セクション（doc-link と doc-db の順序を決める）と、索引の更新で backend を強制する引数があった。どちらも無くなった。`doc_backend` セクションが残っていても、無視され、効果は無い。

レビュー実行主体は別の話である。[レビュー実行主体の切り替え][review-backend-ja] を参照。

[review-backend-ja]: review-backend_ja.md
