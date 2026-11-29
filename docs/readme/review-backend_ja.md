# レビュー実行主体の切り替え

`/forge:review` を実行する主体は、差し替え可能な backend である。現状の候補は、外部依存を持たない agent-review だけである。

プロジェクト設定ファイル `.claude/.forge.yaml`（プロジェクトルート相対）で切り替える。ファイルは任意であり、無ければ既定動作になる。

文書検索は、ここでは切り替えない。導入と設定は [文書検索の導入と設定][setup-doc-link-ja] を参照。

## 設定ファイルの書き方

```yaml
# .claude/.forge.yaml
review:
  backend: agent-review # 現状の候補は agent-review のみ
```

### `review.backend`（レビュー実行主体）

- 指定した backend **だけ**で実行する（明示指定扱い）。利用不能でも代替を選ばず、依頼を送らずにエラー終了する（fail closed）
- 未指定なら候補順で可用性を検査して採用する（**現状の候補は agent-review のみ**。候補が 1 つでも解決の機構は変わらない）
- 許容キーは `backend` のみ

## 引数による強制指定（設定より優先）

| スキル          | 引数               | 挙動                                              |
| --------------- | ------------------ | ------------------------------------------------- |
| `/forge:review` | `--backend <name>` | 指定 backend のみを使う。利用不能なら fail closed |

優先順位は **引数 > `.claude/.forge.yaml` > 既定の候補順**。

## 注意

- `.claude/.forge.yaml` は制約付き YAML サブセットとして読まれる。アンカー・エイリアス（`&` / `*`）、複数行文字列（`|` / `>`）、flow style（`[...]` / `{...}`）は使えず、含まれるとファイル全体が解析不能として明示エラーになる
- レビュー実行主体の候補順の設計根拠・各バックエンドの前提条件は [guide_review_ja.md][guide-review-ja] を参照

[guide-review-ja]: forge/guide_review_ja.md
[setup-doc-link-ja]: setup-doc-link_ja.md
