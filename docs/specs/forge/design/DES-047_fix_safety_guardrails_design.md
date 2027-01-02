---
doc_link_id: DLID-fpfqhpad552k
---

# DES-047 review 本体の修正安全ガードレール設計書 DLID-2p88hjdnrqmc

## 1. 概要 DLID-2r1t18257dv0

`/forge:review` のレビュー本体が、採ると決めた所見を直すときの安全境界を定める。修正と安全検証はレビュー本体の責務であり、
レビュアーは所見を返すだけで、対象を変更しない。

安全境界は、所見単位の逐次適用、所見が指すファイルの allowlist、無関係な変更の禁止、構文検証で構成する。
所見の採否の決め方と、編集の戻し方は、[DES-101 照合して直す][dl-7v02tc]・[編集を戻す][dl-e9rhvq] が定める。

## 2. 修正フロー DLID-4frcfzcyfqs5

### 2.1 baseline DLID-0my9q6ezh23z

修正を始める前に 1 回、直すと決めた所見が指すファイルのフォーマット違反を取得する。

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/capture_syntax_baseline.py" \
  --project-root "${CLAUDE_PROJECT_DIR}" --files-json '<target_files>'
```

baseline は既存違反と今回の修正による新規違反を区別するために使う。

### 2.2 所見単位の逐次適用 DLID-awr5bswac1ry

<!-- satisfies: dl-dwh7nm(885bd3) -->

採ると決めた所見を、次の順で 1 件ずつ処理する。

1. 当該所見の修正だけを適用する
2. 実際に編集したファイルを記録する
3. `verify_fix_safety.py` で allowlist と構文を検証する
4. 結果をレビュー本体が判断する
5. 問題があれば、直すか、自分の編集だけを戻し、対応しなかった理由を記録する
6. 正当な波及修正を維持する場合は理由を記録する

複数所見をまとめて適用してから検証しない。修正は当該所見が指摘した内容に限定し、無関係な
体裁変更やリファクタリングを同時に行わない。

### 2.3 安全検証 CLI DLID-czw3qeb4y368

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/verify_fix_safety.py" \
  --project-root "${CLAUDE_PROJECT_DIR}" \
  --allowed-files-json '<target_files>' \
  --modified-files-json '<当該所見で編集したファイル>' \
  --baseline-json '<baseline>'
```

検証内容:

- `modified_files - allowed_files` を `allowlist_violations` として返す。`allowed_files` は、直すと決めた所見が指すファイルである。レビューの対象は文で伝え、ファイルの一覧を持たないためである
- Markdown、JSON、YAML、TOML は dprint で検証する
  - 整形違反（終了コード 20）は baseline と比較し、修正前からあった違反は省略として記録する
  - 構文を検査できなかったものは、`syntax_unverified`（パス → 理由）に記録する。対象は、dprint がインストールされていない場合（dprint は必須の依存ではない。baseline の取得と同じ判定）と、修正前から同じ終了コードで検査に失敗していた場合（設定の不在・不正など。修正が原因ではない）である
  - 修正後に新しく検査に失敗したもの（構文解析エラーなど。0 / 14 / 20 以外で、baseline と終了コードが異なる、または baseline に記録が無い）は `syntax_errors` に入れる
- Python は副生成物を作らない `ast.parse` で検証する
- Shell は `bash -n` で検証する
- 削除済みファイルは構文検証を省略して記録する
- 未対応拡張子はエラーにせず省略理由を記録する

スクリプトは検出と報告だけを行い、ファイルを書き換えたり自動ロールバックしたりしない。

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
レビュー本体は、事故的な逸脱なら当該所見の編集を戻し、正当な波及修正なら理由を記録して維持する。
`syntax_unverified` に載ったファイルは、変更を維持したうえで、修正報告にファイルと理由を「構文未検証」として明記する。検査していないことを「対応した」に畳まない。

## 4. 責務境界 DLID-w11w017gh44e

<!-- satisfies: dl-373faf(e7c80e) -->

レビュー本体が修正を決定・適用し、検証結果を受けて取り消すかを判断する。

| 責務                                    | 所在           |
| --------------------------------------- | -------------- |
| 所見の報告                              | レビュアー     |
| 所見の当否の確認と採否の決定            | レビュー本体   |
| 修正の適用と取り消し                    | レビュー本体   |
| baseline、allowlist、構文の決定論的検査 | review scripts |
| 再レビューを頼むか終えるかの判定        | レビュー本体   |

検査の script は検出と報告だけを行う。allowlist の逸脱は正当な波及修正でありうるため、機械的に戻すと、正しい修正を消す。

## 5. テスト設計 DLID-m5damxpsgbmg

- `test_capture_syntax_baseline.py`
  - dprint の成功、対象外、違反、利用不能を区別する
- `test_verify_fix_safety.py`
  - allowlist 逸脱と拡張子別構文エラーを検出する
  - 既存違反、未対応拡張子、削除済みファイル、構文未検証（dprint の不在・修正前と同じ検査失敗）を区別する
  - 修正後に新しく生じた dprint の構文解析エラー・実行失敗を、既存違反・未検証・成功に変換しない
  - 検証がファイルを書き換えない
  - Python 検証が `__pycache__` を生成しない

[dl-7v02tc]: ../../resident-reviewer/design/DES-101_resident_reviewer_design.md#311-照合して直す "8049d3724a88 dl-7v02tc"
[dl-e9rhvq]: ../../resident-reviewer/design/DES-101_resident_reviewer_design.md#312-自分の編集を戻す "313c59a65ac4 dl-e9rhvq"
