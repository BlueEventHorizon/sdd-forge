---
doc_link_id: dl-tmj7zb
feature_type: temporary-feature
feature_note: reviewer の所見の受け渡しが成立しない単位を正常終了にしない
---

# REQ-040 reviewer の所見の受け渡し dl-v6y6rw

## 目的と範囲 dl-e1783w

所見を渡せなかった単位が「指摘なし」または一部だけの所見で正常終了になると、利用者はレビュー結果を信用して次へ進んでしまう。[分割レビューの既知の限界][review-limits]のうち、reviewer の所見の書き出し失敗が正常結果と区別できない挙動を変更する。単位が一つの場合にも適用する。

所見を発見する判断の網羅性や evaluator の評価の受け渡しは変更しない。

## 所見の受け渡しの成否 dl-k4hadw

- 確定した所見の受け渡しが成立しない単位は、正常終了にしない。不完全な受け渡し結果を公表しない。
- 所見がないと判断した単位は、所見なしを明示して正常終了できる。所見なしの結果と、結果を渡さなかった状態を区別する。
- reviewer のレビュー対象に対する読み取り専用の契約と、evaluator による独立検証を維持する。

[review-limits]: ../../review/requirements/REQ-029_review_exchange.md#fnc-412-残る見落としを既知の限界として記録する-dl-1stdzw "622728e3f94c dl-1stdzw"
