---
doc_link_id: DLID-fpfqhpad552k
---

# DES-047 review 本体の修正安全ガードレール設計書 DLID-2p88hjdnrqmc

## 1. 概要 DLID-2r1t18257dv0

`/forge:review` 本体が `confirmed_fix` を適用するときの安全境界を定める。修正と安全検証は
review 本体の責務であり、reviewer と evaluator は所見と評価を書き出した時点で、そのラウンドの作業を終える。

安全境界は、所見単位の逐次適用、対象ファイル allowlist、無関係な変更の禁止、構文検証、
ラウンド終了時の独立した変更ファイル確認で構成する。

## 2. 修正フロー DLID-4frcfzcyfqs5

### 2.1 baseline DLID-0my9q6ezh23z

`confirmed_fix` の適用前に、対象ファイルの構文・フォーマット違反を取得する。

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/capture_syntax_baseline.py" \
  --files-json '<target_files>'
```

baseline は既存違反と今回の修正による新規違反を区別するために使う。

### 2.2 所見単位の逐次適用 DLID-awr5bswac1ry

各 `confirmed_fix` を次の順で 1 件ずつ処理する。

1. 当該所見の修正だけを適用する
2. 実際に編集したファイルを記録する
3. `verify_fix_safety.py` で allowlist と構文を検証する
4. 結果を review 本体が判断する
5. 問題があれば本体が編集を戻し、対応しなかった理由を記録する
6. 正当な波及修正を維持する場合は理由を記録する

複数所見をまとめて適用してから検証しない。修正は当該所見が指摘した内容に限定し、無関係な
体裁変更やリファクタリングを同時に行わない。

### 2.3 安全検証 CLI DLID-czw3qeb4y368

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/verify_fix_safety.py" \
  --allowed-files-json '<target_files>' \
  --modified-files-json '<当該所見で編集したファイル>' \
  --baseline-json '<baseline>'
```

検証内容:

- `modified_files - allowed_files` を `allowlist_violations` として返す
- Markdown、JSON、YAML、TOML は dprint で検証する
  - 整形違反（終了コード 20）は baseline と比較し、修正前からあった違反は省略として記録する
  - 構文を検査できなかったものは、`syntax_unverified`（パス → 理由）に記録する。対象は、dprint がインストールされていない場合（dprint は必須の依存ではない。baseline の取得と同じ判定）と、修正前から同じ終了コードで検査に失敗していた場合（設定の不在・不正など。修正が原因ではない）である
  - 修正後に新しく検査に失敗したもの（構文解析エラーなど。0 / 14 / 20 以外で、baseline と終了コードが異なる、または baseline に記録が無い）は `syntax_errors` に入れる
- Python は副生成物を作らない `ast.parse` で検証する
- Shell は `bash -n` で検証する
- 削除済みファイルは構文検証を省略して記録する
- 未対応拡張子はエラーにせず省略理由を記録する

スクリプトは検出と報告だけを行い、ファイルを書き換えたり自動ロールバックしたりしない。

### 2.4 ラウンド終了時の独立検証 DLID-9ndks7wn78t8

所見ごとの自己申告に依存しない変更ファイル集合を取得する。

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/collect_modified_files.py"
```

出力の `files` を、`target_files` と正当な波及修正として記録したファイルの和集合に照らして
`verify_fix_safety.py` で再検証する。パス抽出は NUL 区切りの git porcelain 出力をスクリプトが
処理し、AI が行や rename 表現を手作業でパースしない。

## 3. 出力と判断 DLID-c4tn6e2qda52

`verify_fix_safety.py` は次の構造を返す。

```json
{
  "status": "ok",
  "allowlist_violations": [],
  "syntax_errors": {},
  "syntax_skipped_preexisting": [],
  "syntax_skipped_unsupported": [],
  "syntax_skipped_deleted": [],
  "syntax_unverified": {},
  "syntax_ok": []
}
```

`allowlist_violations` または `syntax_errors` が非空なら `status: "violations"` とする。`syntax_unverified` は status を変えない。
review 本体は、事故的な逸脱なら当該所見の編集を戻し、正当な波及修正なら理由を記録して維持する。
`syntax_unverified` に載ったファイルは、変更を維持したうえで、修正報告にファイルと理由を「構文未検証」として明記する。検査していないことを「対応した」に畳まない。

## 4. 責務境界 DLID-w11w017gh44e

レビュー本体が修正を決定・適用し、検証結果を受けて取り消すかを判断する（DLID-yet8ka1bmhgx）。

| 責務                                    | 所在           |
| --------------------------------------- | -------------- |
| 所見の書き出し                          | reviewer       |
| 所見の当否の評価の書き出し              | evaluator      |
| `confirmed_fix` の決定                  | review 本体    |
| 修正の適用と取り消し                    | review 本体    |
| baseline、allowlist、構文の決定論的検査 | review scripts |
| 次ラウンドと終端の判定                  | review 本体    |

## 5. テスト設計 DLID-m5damxpsgbmg

- `test_capture_syntax_baseline.py`
  - dprint の成功、対象外、違反、利用不能を区別する
- `test_verify_fix_safety.py`
  - allowlist 逸脱と拡張子別構文エラーを検出する
  - 既存違反、未対応拡張子、削除済みファイル、構文未検証（dprint の不在・修正前と同じ検査失敗）を区別する
  - 修正後に新しく生じた dprint の構文解析エラー・実行失敗を、既存違反・未検証・成功に変換しない
  - 検証がファイルを書き換えない
  - Python 検証が `__pycache__` を生成しない
- `test_collect_modified_files.py`
  - modified、added、deleted、renamed、untracked を抽出する
  - 空白、非 ASCII、改行、`->` を含むパスを正しく扱う

## 6. 未確定事項 DLID-5s3d3ywckrjz

なし。
