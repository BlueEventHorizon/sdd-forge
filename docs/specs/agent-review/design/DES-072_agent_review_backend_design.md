---
doc_link_id: DLID-rzp2zxe38068
spec_type: design_basic
---

# DES-072 agent-review バックエンド設計（基本設計） DLID-rzvsae6xtwn4

詳細設計は [DES-096][des-096] に書く。

## 1. 概要 DLID-wma6qrxsg898

`agent-review` は、read-only カスタム Agent `reviewer` を実行主体とするレビューバックエンド SKILL である。SKILL が担うのは**可用性検査だけ**であり、reviewer の起動と所見の受け渡しは `/forge:review` 本体が直接行う（[DES-084][des-084]・[REQ-029][req-029]）。

バックエンドは Agent セッション、レビュー履歴、DB レコード、解放すべき資源を保持しない。

## 2. アーキテクチャ DLID-t6ybwc54kjbd

この構成は、次の要件を全体の構成で受ける（詳細設計のどの節も受けない）。

- 本体が reviewer をラウンドごとに新しく起動する（下図の本体から reviewer への辺。DLID-mh9ffqf4s4fx）
- 構成要素は SKILL・カスタム Agent・プラグイン内の script と文書だけで、外部のツールや常駐の資源を持たない（DLID-79xpgntmyf5k）

```mermaid
flowchart LR
    Body["/forge:review 本体"]
    Backend["agent-review SKILL"]
    Agent["reviewer<br/>custom Agent"]
    Parts["reviewer が呼ぶ script・文書"]

    Body -->|"可用性検査"| Backend
    Backend -->|"定義を読む（起動しない）"| Agent
    Backend -->|"存在を確かめる"| Parts
    Body -->|"review_id / round_number（ラウンドごとに新規起動）"| Agent
```

### 2.1 コンポーネント DLID-x7dezwckz2wf

| コンポーネント       | 責務                                                                                                   |
| -------------------- | ------------------------------------------------------------------------------------------------------ |
| `agent-review` SKILL | 可用性検査（reviewer の定義と、reviewer が呼ぶ script・文書の確認）。`retains_context` の申告          |
| `reviewer` Agent     | 対象と規範の読解、所見の判断、script 経由での所見の書き出し（[DES-084 §4.2][des-084-reader]）          |
| `/forge:review` 本体 | 依頼の公開、バックエンド選択、reviewer・evaluator の起動、所見と評価の吟味、修正、次ラウンド、終端処理 |

本体は reviewer を `forge:reviewer` として起動する。reviewer の定義が成立しているか、reviewer が呼ぶ script と読む文書が揃っているかの確認は、`agent-review` が可用性検査として持つ。

## 3. 未確定事項 DLID-0bwzvms367gn

なし。

[des-084]: ../../review/design/DES-084_reviewer_design.md "8c2b6feac5f9 DLID-j50s0xwkwx00"
[des-084-reader]: ../../review/design/DES-084_reviewer_design.md#42-reviewer-dlid-9g02qf2eewvf "4b901166af13 DLID-9g02qf2eewvf"
[req-029]: ../../review/requirements/REQ-029_review_exchange.md "c0550380036d DLID-5vrs9fnet7de"
[des-096]: DES-096_agent_review_backend_detail_design.md "437131472615 dl-d01exn"
