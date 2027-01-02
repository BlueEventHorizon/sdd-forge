---
doc_link_id: DLID-8s8p9ah1hyry
---

# DES-077 agenda 表示層設計書 DLID-e7xf3zm4rsdg

## 1. 概要 DLID-j5ckxcbfs60h

データ保存層・状態遷移・CLI 設計は親設計書 [DES-075][des-075] が持ち、本書は agenda の表示層（`agenda_render.py`）を扱う。ここで生成する HTML は、現行の `review`・`consult` の提示状態とは別である。

## 2. 生成形式と初回表示 DLID-gsa241gvajgp

### 2.1 HTML の採用理由 DLID-ckyqfkz34eb2

<!-- satisfies: DLID-wfxec5hcjrpq(4d1235) -->

HTML を採用する。項目の一覧と詳細を同じページに置け、アンカーリンク `#item-01` で識別子から項目に直接到達できる。

### 2.2 初回表示のトリガー（`open` コマンド） DLID-ybvr5jsha2k0

`agenda_wrapper.py start` は記録のパスを返し、表示物は同じディレクトリに生成される。ブラウザで開く操作は生成とは別である。macOS では、生成した `agenda.html` を `open` で開ける。

- **理由**: OS 標準の `open`（macOS）1 コマンドで、ローカルファイルをブラウザで開ける。専用の提示手段を追加せずに済み、既存の「サーバー不要・`file://` 前提」の設計方針を変えずに満たせる
- 初回に開いたタブは §4 の自動追従によって最新状態に追従するため、`record` のたびに開き直す必要はない

## 3. テンプレートの構造 DLID-gmcgrtf5m2js

出力はアジェンダ表と項目カードからなる。`config.identity` が `review` の場合、本文の見出しは `review`（CSS が接頭ラベルを付ける）、タブのタイトルは `アジェンダ: review` とする。HTML は表示専用であり、状態の保存には使わない。

```html
<!-- head: <title>アジェンダ: {identity}</title> -->
<main><!-- 行長を抑えるコンテンツ幅コンテナ -->
<header>
<h1>{identity}</h1><!-- 「アジェンダ」の接頭ラベルは CSS（h1::before）が付ける -->
<!-- 生成物であることを示す注記 -->
<p class="generated-notice">この提示は agenda_render.py によって {generated_at} に生成された。手編集しても保存されない。</p>
</header>

<table id="agenda-summary"><!-- ID/項目/重要度/状態/結果・課題 の一覧。
  状態セルは <span class="status-pill" data-status="{状態表示文言}"> で包む（§3.3）。
  直前に変わった項目の行は <tr data-changed="true"> とする（§3.1b） --></table>

<section id="item-01" data-changed="{is_last_changed}"><!-- アンカーリンク到達点。項目カード -->
  <div class="gutter"><span class="state-dot changed"></span></div><!-- §3.1: 状態表示はガターのドット 1 点に集約する -->
  <h2>
    <span class="item-no">[01]</span>{title}<!-- title は必須ではない。空なら id を表示して項目を識別できるようにする -->
    <span class="severity-badge" data-severity="{severity}">{severity}</span><!-- §3.1a。severity_field 未指定、または値が無ければ本要素を出力しない -->
  </h2>
  <dl><!-- ラベル列（チップ）と本文列を分離し、複数項目を縦走査で比較できるようにする。
    直前に変わった欄は <dt>/<dd> の双方へ data-changed="true" を付ける（§3.1b） -->
    <dt>問題</dt><dd>...</dd><!-- items[].problem。空なら本行を出力しない -->
    <dt>背景</dt><dd>...</dd>
    <dt>本質</dt><dd>...</dd>
    <dt class="label-recommend">推奨</dt><dd>...</dd><!-- items[].recommendation。空なら本行を出力しない -->
    <dt class="label-decision">決着</dt><dd>...<!-- 未定は <span class="undecided">(未定)</span> --></dd>
  </dl>
</section>
</main>
```

- アジェンダ表で項目全体と各項目の状態を示し、同じ提示内のカードで詳細を示す
- `agenda_render.py` は `agenda.json` の内容のみから HTML 文字列を組み立てる。AI が HTML を直接書く経路を持たない
- 生成元と生成時点を示す注記をヘッダに置く
- 出力値は `html.escape()` を通す（§6）

### 3.1 状態表示は背景全面ではなく「ガターのドット 1 点」に集約する DLID-yrbpcez5mcmf

<!-- satisfies: DLID-8tpfwph5wzfj(de39c1) -->

変更箇所（[REQ-021 変更箇所の可視化][DLID-8tpfwph5wzfj]）の強調は、**カード左側の余白（ガター）に置く小さなドット 1 点に色を集約する**方式で表す（カード全体の背景色 + 左ボーダーによる強調は採らない）。

- **理由**: カード全体を塗ると、severity バッジ（§3.1a）の配色と合わせて色の意味が重なり、画面が騒がしくなる。ガターの小さなドットに絞ることで、状態が「今どうなっているか」を示す信号を 1 箇所に限定できる
- 「対話中」の表示（`.state-dot.current`）は廃止した——[REQ-019][req-019]はこの機構を要求しておらず、人間は生きた対話そのものから「今何を話しているか」を把握でき、別途表示層へ伝える必要がない（設計判断。要件文書自体は変更していない）

### 3.1a 重大度は絵文字ではなく「パステル配色 + テキストラベル」で表す DLID-h3hyw6q2h0k3

<!-- satisfies: DLID-w1fwjdysx0yb(ccf1da) -->

重大度（`critical`/`major`/`minor` 等）を絵文字（🔴🟡🟢）だけで表現しない。絵文字は「形が同じ円で色だけが違う」ため、**色以外の手がかりを持たない表現**であり、[WCAG 2.2 達成基準 1.4.1「色の使用」](https://www.w3.org/TR/WCAG22/#use-of-color)が要求する「色を、情報を伝える・操作を示す・応答を促す・視覚要素を区別するための唯一の視覚的手段として使用しない」に反するためである。

- 重大度は**パステル調（低彩度・高明度）の背景色またはボーダー + 短いテキストラベル**の併用で表す。色だけでなく文字でも重大度が判別できるようにする
- きつい原色は避ける（利用者の要望）
- 具体的な配色の値（色コード）は本設計書で確定しない。実装後に生成された `agenda.html` を見ながら利用者と調整する（§3.2 と同じ扱い）

**中立性原則との整合**: `agenda_render.py` は `severity` というキー名を決め打ちせず、**`config.severity_field`（[DES-075 データ設計][DLID-k0e7merjnkkq]）が指定するキー名**を参照してバッジを表示する。`severity_field` が未指定（`null`）の場合、バッジは表示しない。

**値は 2 箇所を探す**。`items[].fields` の中を先に見て、そこに無い（または空の）場合は項目の直下を見る。呼び出し側が属性を `fields` にまとめるか項目の直下に置くかは呼び出し側の都合であり、表示層はどちらでも同じバッジを出す。両方に無ければバッジを出さない。

```html
<span class="severity-badge" data-severity="{severity}">{severity}</span>
```

- `data-severity` の値（`critical`/`major`/`minor` 等）は呼び出し側が渡した文字列そのままであり、agenda 側はこの値の意味（重大度の順序等）を解釈しない。CSS の配色は表示上の対応であり、記録側の受理条件には関与しない

### 3.1b 変更箇所は欄の粒度まで示す DLID-qb5db41da4ex

<!-- satisfies: DLID-8tpfwph5wzfj(de39c1) -->

§3.1 のドットは「**どの項目**が変わったか」を示す。加えて、その項目の「**どの欄**が変わったか」を欄そのものの見た目で示す。

- [DES-075 の直前の更新][DLID-2zcdhf2gg9tx] が定める `last_changed_fields` の**フィールド名**を使う。表示層はこの配列が空かどうかだけでなく、中身の名前を見る
- 名前は入れ子表記に対応させる。`decision.by` が変わったなら「決着」欄（`decision`）が変わったものとして扱う。表示上の 1 欄が記録上の複数フィールドに対応するのは決着欄だけである
- 変わった欄は `<dt>` と `<dd>` の双方へ `data-changed="true"` を付ける。付かない側（変化が無い欄）を既定とする
- アジェンダ表（`#agenda-summary`）の該当項目の行にも `<tr data-changed="true">` を付ける。項目カードまで下りなくても、俯瞰の段階でどの行が動いたかが分かる
- **色だけに意味を依存させない**（[WCAG 2.2 達成基準 1.4.1](https://www.w3.org/TR/WCAG22/#use-of-color)）。背景の淡い色に加え、左端の帯（`border-left` / `box-shadow`）という形の手がかりを併用する

記録側が「直前の 1 回」だけを保持することが前提である。項目ごとに印が積み上がる記録の下では、本節の表示は「全部が変更済み」に飽和して機能しない。

### 3.2 CSS の適用対象（値は実装時に決定） DLID-wda6nrx4kkk3

<!-- satisfies: DLID-esgfvdc3qqdb(1dbca8) -->

どのセレクタが何をスタイリングするかは設計事項として以下に固定する。**具体的な値（色コード・px サイズ等）は本設計書で確定しない**——実装後に生成された `agenda.html` を実際に見て、利用者と調整しながら決める（[design_principles_spec.md][design-principles-spec]「実行後に人間が体感して決める値」と同じ扱い）。

| セレクタ                                         | 適用対象                                                                                       | 備考                                                                                                                                                                                                                |
| ------------------------------------------------ | ---------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `body`, `main`                                   | 全体のベースフォント・行間・背景色・コンテンツ幅                                               | 落ち着いたトーンとする（きつい原色は避ける）。ワイド画面で行長が伸びすぎないよう本文幅を制限する                                                                                                                    |
| `h1`, `h2`                                       | タイトル階層（アジェンダ全体タイトル / 項目タイトル）                                          | 階層が視覚的に区別できる程度の差（フォントサイズ・太さ）。「アジェンダ」の接頭ラベルは `h1::before` が付ける                                                                                                        |
| `.generated-notice`                              | 生成物であることを示す注記（§2.1 [REQ-021 提示は生成物であると読み取れる][DLID-esgfvdc3qqdb]） | 本文より控えめな見た目（例: 小さめ・薄い色）にして目立たせすぎない                                                                                                                                                  |
| `#agenda-summary`                                | アジェンダ表（ID/項目/重要度/状態/結果・課題）                                                 | 罫線・余白で表として読みやすくする                                                                                                                                                                                  |
| `.status-pill[data-status]`                      | アジェンダ表の「状態」欄（§3.3）                                                               | パステル配色のピル + テキストラベル。値は状態表示文言そのままで、未知の値は既定の配色にフォールバックする（severity バッジと同じ扱い）                                                                              |
| `.state-dot.changed`（`section` 内のガター要素） | 変更箇所の状態表示（§3.1）                                                                     | ガターに置く小さいドットのみに色を使う。カード背景・ボーダーは塗らない                                                                                                                                              |
| `dt[data-changed]`, `dd[data-changed]`           | 直前に変わった欄（§3.1b）                                                                      | 淡い背景色 + 左端の帯（`border-left`）。帯の分だけ本文が動かないよう負のマージンで位置を戻す。ラベルチップは濃い色へ振る                                                                                            |
| `#agenda-summary tbody tr[data-changed]`         | 直前に変わった項目の一覧行（§3.1b）                                                            | 淡い背景色 + 先頭セルの帯（`box-shadow: inset`）。hover の配色を上書きしない                                                                                                                                        |
| `.severity-badge[data-severity]`                 | 重大度バッジ（§3.1a）                                                                          | パステル配色（低彩度・高明度）+ テキストラベルを併用する。色だけに意味を依存させない（[WCAG 2.2 達成基準 1.4.1](https://www.w3.org/TR/WCAG22/#use-of-color)）                                                       |
| `section`                                        | 項目ごとの区切り（アンカーリンク到達点）                                                       | 項目を独立したカード（面）として区切る。状態によらず常にニュートラル                                                                                                                                                |
| `dt`, `dt.label-recommend`, `dt.label-decision`  | 問題/背景/本質/推奨/決着のラベルチップ                                                         | 背景色 + 白抜き文字のチップ。均等割付で引き伸ばさない（利用者の要望）。ラベル列と本文列は分離し、縦走査で欄を比較できるようにする。問題・推奨（任意フィールド）は記入があるときだけ行を出す（空のチップを並べない） |

### 3.3 「状態」欄の導出（独立フィールドを持たない） DLID-s0h8dynx7kf8

<!-- satisfies: DLID-ccxz0c24ryz8(525916) -->

[DES-075 の状態の表現][DLID-dqgzt9xagwxw] の通り、項目は独立した状態フィールドを持たない。アジェンダ表（`#agenda-summary`）の「状態」欄は、`background`・`essence`・`decision` の記入有無から導出する。

```mermaid
stateDiagram-v2
    [*] --> 未着手
    未着手 --> 進行中: 背景または本質が記入される
    進行中 --> 決着済み: 結論（decision）の3値がそろう
    決着済み --> [*]
```

| 状態     | 判定条件（`agenda_render.py`が`agenda.json`を読んで導出）       | 表示文言                                                               |
| -------- | --------------------------------------------------------------- | ---------------------------------------------------------------------- |
| 未着手   | `background`・`essence`のいずれも空                             | 「未着手」                                                             |
| 進行中   | `background`・`essence`のいずれかが非空で、まだ決着していない   | 「進行中」                                                             |
| 決着済み | `decision` の 3 値（`by`・`outcome`・`reason`）がすべて空でない | `decision.outcome` の自由記述を表示する。agenda はその意味を解釈しない |

表示は書き込み順を見ない。[DES-075 遷移の必要条件][DLID-58fjknx8x76s] が要求するのは、`decision` の値を加える時点で `background` と `essence` が両方とも非空であることだけであり、背景と本質の先後や決着の 3 値の順序は定めない。

## 4. 表示の更新方式（自動追従） DLID-x0zexe72k996

**開いているブラウザタブは、記録の更新を検知して自動的に全体を再読み込みする。**利用者に手動リロードを求めない（`record` は議論の進行中に繰り返し発生する操作であり、その度の手動リロードは agenda:[REQ-021 変更箇所の可視化][DLID-8tpfwph5wzfj] の趣旨「利用者に差分を探させない」を実運用で損なうため）。

### 4.1 技術的根拠: `<script src>` タグの動的差し替え DLID-5dwyjme6s6kw

`fetch`/`XHR` は `file://` オリジンで CORS 制約によりブロックされるが、**`<script>` タグの `src` 読み込みはこの制約を受けない**。この性質を用いて、サーバーを立てずにファイルの内容変化をページへ伝える（実機の `file://` 環境で動作検証済み）。

### 4.2 採用方式: 世代番号の比較による全体再読み込み DLID-s8t7ab2se581

<!-- satisfies: DLID-kr6q98nabe64(597bd8) -->

`agenda_render.py` は記録側のトリガー（[DES-075 再描画のトリガー][DLID-f8rj3w7wjrzr]）で、次の 2 ファイルを毎回まるごと再生成する。

| ファイル          | 内容                                                                                                                 |
| ----------------- | -------------------------------------------------------------------------------------------------------------------- |
| `agenda.html`     | 全項目の完全な内容（§3 のテンプレート）+ 自動追従スクリプト（生成時点の `content_version` を世代番号として埋め込む） |
| `agenda_state.js` | `window.AGENDA_STATE = {"contentVersion": <整数>};` のみを持つ軽量ファイル                                           |

`agenda.html` に埋め込む固定スクリプトは次のように振る舞う。

1. 数秒ごとに `agenda_state.js` を §4.1 の手法（`<script src="agenda_state.js?t=<timestamp>">` の差し替え。クエリはブラウザキャッシュ回避のため）で読み込む
2. 読み込んだ `contentVersion` が、自ページに埋め込まれた世代番号と**同じ**なら何もしない。**異なる**なら `location.reload()` でページ全体を再読み込みする

世代番号には `agenda.json` の `content_version`（[DES-075 データ設計][DLID-k0e7merjnkkq]。書き込みごとに増える整数）をそのまま使う。世代番号が変わらない限り再読み込みが起きないため、「読んでいる最中に定期リロードでページ先頭へ戻される」ことはない。

**部分更新（DOM の差し替え）は持たない**。`agenda_wrapper.py` が公開する `start` / `record` はいずれも store の書き込み系関数を呼ぶ操作であり、常に全項目の再表示が要る。「本文を変えずに軽量な状態フラグだけを更新する」という書き込みが存在しないため、全体再読み込みと部分更新を使い分ける複雑さに見合う利得が無い。

### 4.3 スクロール位置の保持 DLID-b4fmdbge19bc

§4.2 の `location.reload()` でスクロール位置が失われることを防ぐため、`pagehide` 時にスクロール位置を `sessionStorage` へ保存し、読み込み後に復元する。`sessionStorage`・`window.scrollTo` は**ページ自身の中だけで完結する API** であり、`file://` の CORS 制約に抵触しない。`sessionStorage` へのアクセスが例外を投げる環境でもページ表示自体は成立させる（try/catch で包む）。

## 5. テスト設計 DLID-ps0be4pzpnf0

- **単体テスト対象**:
  - `agenda_render.py`: `last_changed_fields`に応じた`data-changed`属性の付与（項目カード・一覧行に加え、変わった**欄**の`<dt>`/`<dd>`にも付くこと・変化の無い欄には付かないこと・`decision.by`のような入れ子表記が「決着」欄に対応すること。§3.1b）、HTMLエスケープ（機密情報・特殊文字を含む本文の安全な出力）、生成物注記の出力、`config.severity_field`が指定されている場合に、その値を`fields`の中と項目の直下の順で探してバッジとして出力すること・`fields`側が空でも直下に値があればバッジが出ること・未指定または両方に値が無い場合にバッジ要素自体が出力されないこと（§3.1a）、自動追従スクリプトが`agenda.html`に埋め込まれ生成時点の`content_version`を世代番号として持つこと・`agenda_state.js`の生成内容が`contentVersion`のみを持つこと（§4.2）、`problem`/`recommendation`が非空のときだけ対応する行が出力されること（§3）
  - `agenda_store.py`: 書き込み成功後に`agenda.html`と`agenda_state.js`の両方が再生成されること、`finish`の削除が両ファイルに及ぶこと
- **手動検証観点**（ブラウザの実際の挙動に依存し、単体テストで機械的に保証できない事項）:
  - `open` コマンドでの初回表示が実際のブラウザで動作すること
  - `record` 実行後、開いているタブが数秒以内に自動で再読み込みされ、スクロール位置が保持されること（§4.2・§4.3）

## 6. 使用する既存コンポーネント DLID-cajbkn0b59p6

HTML のエスケープには Python 標準ライブラリの `html.escape()` を使う。

[des-075]: DES-075_agenda_mechanism_design.md "c62c2d98b603 DLID-vyz6fzhdfk3a"
[DLID-k0e7merjnkkq]: DES-075_agenda_mechanism_design.md#4-データ設計スキーマ-dlid-k0e7merjnkkq "1a75da43af0d DLID-k0e7merjnkkq"
[DLID-2zcdhf2gg9tx]: DES-075_agenda_mechanism_design.md#直前の更新の一意性last_changed_fields-dlid-2zcdhf2gg9tx "45c9b0539019 DLID-2zcdhf2gg9tx"
[DLID-dqgzt9xagwxw]: DES-075_agenda_mechanism_design.md#状態の表現独立した状態語彙を持たない-dlid-dqgzt9xagwxw "43815dc298a2 DLID-dqgzt9xagwxw"
[DLID-58fjknx8x76s]: DES-075_agenda_mechanism_design.md#51-遷移の必要条件-dlid-58fjknx8x76s "b5db36a54e13 DLID-58fjknx8x76s"
[DLID-f8rj3w7wjrzr]: DES-075_agenda_mechanism_design.md#81-再描画のトリガー呼び出し側から独立させる-dlid-f8rj3w7wjrzr "26129a3c7f7d DLID-f8rj3w7wjrzr"
[design-principles-spec]: ../../../../../plugins/forge/docs/design_principles_spec.md "b882944182e7 DLID-061pwjejh6yc"
[DLID-8tpfwph5wzfj]: ../requirements/REQ-021_agenda_display.md#変更箇所の可視化-dlid-8tpfwph5wzfj "de39c1002054 DLID-8tpfwph5wzfj"
[DLID-esgfvdc3qqdb]: ../requirements/REQ-021_agenda_display.md#提示は生成物であると読み取れる-dlid-esgfvdc3qqdb "1dbca8a78ec8 DLID-esgfvdc3qqdb"
[req-019]: ../requirements/REQ-019_agenda_record.md "cbe7d8ae3ed5 DLID-0868m80sm7hy"
