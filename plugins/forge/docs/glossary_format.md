---
doc_link_id: DLID-z571pg6rda7f
---

# 用語集 デフォルトフォーマット DLID-42d51easw9qm

用語集のファイルの構造・ID・命名を定める。用語の命名と本文での表記は [document_style_guide.md §9][document-style-guide-9] に従う。

---

## 配置と ID DLID-wc2vmnt3a0w3

- doc_type は `glossary` とする（[doc_structure_format.md][doc-structure-format]）
- 要件側の用語集は、要件定義書と同じ ID 体系で採番する。プロジェクトに要件 ID の体系が無いときは、[requirement_format.md][requirement-format] の要件ID カタログの `GLS` を使う
- 設計側の用語集は、設計書と同じ ID 体系で採番する（設計書の既定は `DES`）
- 採番は、`next-spec-id` スキルで行う（要件定義書・設計書と同じ）。手で番号を決めない
- ファイル名は `{用語集 ID}_{name}_glossary.md` とする。`{name}` は英語のスネークケースで、その用語集が対象とする範囲を表す名前にする

## 文書冒頭の用語集の行 DLID-e67dws213kme

用語集を使う要件定義書・設計書は、タイトル行の直後に、用語集の ID を 1 行で書く。複数あるときは `、` で区切る。

```markdown
# {要件ID} {機能名} 要件定義書

用語集: [{用語集の ID}][{ラベル}]

[{ラベル}]: {用語集への相対パス}
```

- 設計書は、設計側の用語集の ID に続けて、入力の要件定義書の冒頭にある用語集の ID を書く
- 用語集の ID は、文書を指す言及なので、リファレンスリンクで書く（[document_style_guide.md §5.1][document-style-guide-5-1] の系統 (3)）。リンクの定義は文書末尾に置く
- 用語集の ID は、リンクの表示名から取り出せる（`[GLS-001][gls-001]` なら `GLS-001`）
- 用語集が無い文書には、この行を書かない

## 本体フォーマット DLID-1dx3mwg7gq3g

```markdown
# {用語集 ID} {対象} 用語集

| 用語     | 定義                                    | 前提の用語 | 使わない言い換え       |
| -------- | --------------------------------------- | ---------- | ---------------------- |
| 確定 Foo | 承認を経た Foo。下書きの Foo を含まない | Foo        | 最終 Foo、公開済み Foo |
```

| 列               | 書くこと                                                                                        |
| ---------------- | ----------------------------------------------------------------------------------------------- |
| 用語             | 用語の名前。`[ ]` を付けない。1 つの用語は 1 行に書く                                           |
| 定義             | 日常の意味との違いが分かる定義                                                                  |
| 前提の用語       | 定義の理解に必要な、別の用語。前提の用語を先の行に定義する。無ければ `なし`                     |
| 使わない言い換え | 同じ概念を指すが、使わない別名。本文でこれが現れたら、用語の取り違えとして扱う。無ければ `なし` |

[document-style-guide-5-1]: document_style_guide.md#51-パス表記-dlid-8e3fnkg4dw54 "a4a5866602fb DLID-8e3fnkg4dw54"
[document-style-guide-9]: document_style_guide.md#9-用語-dlid-dgkks0jxv46c "fa61d0714f9e DLID-dgkks0jxv46c"
[doc-structure-format]: doc_structure_format.md "776f3c99a799 DLID-cbr02jpbxfcs"
[requirement-format]: requirement_format.md "f4cd0d805bdd DLID-c13gr4qbk4vm"
