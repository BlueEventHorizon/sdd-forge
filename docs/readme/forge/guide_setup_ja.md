# セットアップ・ユーティリティガイド

プロジェクトの初期設定、バージョン管理、ルール整理などの運用系スキル。

## setup-version-config

プロジェクトをスキャンしてバージョン管理対象を検出し、`.version-config.yaml` を生成する。`update-version` の前提条件。

```
/forge:setup-version-config
```

引数なし。

### いつ使うか

- プロジェクトで初めてバージョン管理を設定するとき
- プロジェクト構造を変更したとき（プラグイン追加、README フォーマット変更など）

### 実行フロー

1. 既存 `.version-config.yaml` の確認（更新 / 再生成 / キャンセル）
2. `scan_version_targets.py` でバージョンファイル・README・CHANGELOG を自動検出
3. 検出結果を表示し、対話的に設定を調整（各ターゲットの `scope` の候補も確認する）
4. `.version-config.yaml` を書き出し

### 設定の構造

```yaml
targets:
  - name: forge # ターゲット名
    version_file: plugins/forge/.claude-plugin/plugin.json # バージョンファイル
    version_path: version # JSON パス
    scope: # 自動検出の対象（無いターゲットは自動検出されない）
      - plugins/forge/**
    sync_files: # 同期するファイル
      - path: README.md
        pattern: "| **forge** | {version} |"
        filter: "| **forge**"

changelog:
  file: CHANGELOG.md
  format: keep-a-changelog
  git_log_auto: false

git:
  tag_format: "{target}-v{version}"
  commit_message: "chore: bump {target} to {version}"
  auto_tag: false
  auto_commit: false
```

---

## update-version

`.version-config.yaml` に基づいてバージョンを一括更新する。CHANGELOG への git log 自動反映にも対応。利用者が明示的に起動したときだけ実行される（自然言語のトリガーでは起動しない）。

```
/forge:update-version [target] <patch | minor | major | X.Y.Z>
```

| 引数                        | 説明                                                                          |
| --------------------------- | ----------------------------------------------------------------------------- |
| `target`                    | ターゲット名（省略時は `scope` に一致する変更から自動検出。複数候補時は選択） |
| `patch` / `minor` / `major` | バンプ種別                                                                    |
| `X.Y.Z`                     | バージョン番号を直接指定                                                      |

### 使用例

```bash
/forge:update-version patch                # 変更が検出されたターゲットを自動選択してパッチバンプ
/forge:update-version forge 0.1.0          # forge を 0.1.0 に更新
/forge:update-version marketplace minor    # marketplace をマイナーバンプ
```

### 実行フロー

1. `.version-config.yaml` の読み込み
2. 対象ターゲットの決定（未指定なら `scope` に一致する変更から自動検出）
3. 現在のバージョン取得
4. main ブランチと比較（既にバンプ済みなら確認）
5. 新バージョンを計算
6. コミット履歴を収集（CHANGELOG 用）
   - 前バージョンのタグを、prefix の有無 × `v` の有無の 4 通りで検索する。単純な形式から順に見て最初に実在したものを採る（例: `1.2.3` → `v1.2.3` → `foo-1.2.3` → `foo-v1.2.3`）。見つからない場合は CHANGELOG の前エントリ日付で代替する
7. ファイル更新
   - `version_file`（plugin.json 等）を更新
   - `sync_files`（README 等）のバージョンを同期
8. カタログ（marketplace）のバンプ提案
9. CHANGELOG にエントリを挿入
10. README への影響を判定（必要なら更新）
11. テスト実行（`tests/` がある場合）
12. git 操作（commit / push / tag を確認。タグ名は既存タグの形式に合わせる）

### エラー時の対応

| 状況                          | 対応                                            |
| ----------------------------- | ----------------------------------------------- |
| `.version-config.yaml` がない | `/forge:setup-version-config` の実行を案内      |
| 指定ターゲットが存在しない    | 利用可能なターゲット一覧を表示                  |
| テスト失敗                    | バージョン更新は完了済み。テスト修正後に commit |

## help

forge スキル一覧を表示し、選択したスキルの引数をガイド付きで構成して実行する。

```
/forge:help
```

引数なし。

### ウィザードの流れ

1. **スキル選択**: 一覧が表示され、その中から選ぶ
2. **引数構成**: 選択スキルに応じた対話形式の質問
3. **コマンド確認**: 構築されたコマンドを表示して実行確認

```
利用可能な forge スキル:

  review                           : コード・文書を別の AI に見せ、所見を確かめて直す
  consult                          : 利用者との対話。分かりやすく伝えて判断を得る。論点ごとに要旨と推奨案
  start-requirements               : 要件定義書の作成。3モード対応
  start-design                     : 設計書の作成。レビュー+自動修正→commit
  start-plan                       : 計画書の作成。レビュー+自動修正→commit
  start-implement                  : 計画書から実装・レビュー・計画更新
  start-uxui-design                : デザイントークン・UI 視覚仕様を創造
  create-requirements-from-plan-mode: plan mode の Markdown plan から要件定義書を作成
  merge-specs                      : 2 つの仕様 DIR（基本 / 追加）の齟齬を内容単位で解消
  migrate-satisfies                : 設計書の本文にある要件の識別子を充足の宣言へ移し、抜けを補う
  onboarding                       : forge の基盤文書を読み、規範ブロックを CLAUDE.md へ転記（承認のうえ）
  query-db-rules                   : プロジェクトのルール文書を検索
  query-db-specs                   : プロジェクトの仕様文書を検索
  update-db-rules                  : ルール文書の索引を更新
  update-db-specs                  : 仕様文書の索引を更新
  setup-doc-structure              : .doc_structure.yaml を対話的に生成
  setup-version-config             : .version-config.yaml を対話的に生成
  update-version                   : バージョンを一括更新。CHANGELOG 自動反映
```
