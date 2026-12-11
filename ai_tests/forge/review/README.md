# review の分割実行の確認

## 目的

大きな対象に `/forge:review` を実行したとき、次を確かめる。

1. 複数の単位が編成され、reviewer・evaluator の並行起動から終端まで通る
2. 仕込んだ欠陥が所見として挙がる

判定は AI の振る舞いに依存して揺れ、費用もかかるため、CI のゲートの対象外とし、手動で実行する。

## 対象

- `target/`: 実在する要件定義書・設計書の写し（原本。実行の対象にしない）
- `expected.md`: `target/` に仕込んだ欠陥の一覧

## 手順

1. `work/` を削除し、`target/` の内容を `work/` に複写する
2. `/forge:review --dirs ai_tests/forge/review/work --auto` を実行する
3. 実行を終えたら、`work/` を削除する

## 結果の読み方

- `roster.json` の単位が 2 つ以上で、全単位が同じ `round_number` で回っていること
- `expected.md` の欠陥のうち、挙がったものと見逃したものの数
- 終端のあとで、`.temp/forge/review/` に何も残っていないこと
