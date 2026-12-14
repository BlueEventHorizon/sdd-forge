#!/usr/bin/env python3
"""持ち分と参照用の文書の文章量を数え、基準の超過を返す（DES-066 §3.15 M-02）。

各ファイルを UTF-8 で読み、文字数（``len`` の値。改行も 1 文字として数え、変換しない）を数える。
``owned_chars``・``references_chars`` はそれぞれのグループの合計で、同じパスが両方に現れても
それぞれに数える。何も書かない（読み取りだけ）。

``--reference-candidates`` では、絶対パスを正規化してから持ち分と重なるパス・候補の重複を除き、
残る ``references`` を入力順で返し、その一覧を測る。

読めない（存在しない・ファイルでない・権限が無い）・UTF-8 でない・絶対パスでないものがあれば、
すべてを ``errors`` に並べて失敗する（部分的な結果は返さない）。

## 終了コード

| code | 意味                                                             |
| ---- | ---------------------------------------------------------------- |
| 0    | 数えた（標準出力に files・owned_chars・references_chars・超過）  |
| 1    | 区別のないエラー（標準出力の ``errors`` に理由）                 |
| 2    | 引数を受理できない（``argparse``。``--owned`` の指定が無い場合） |

Usage:
    python3 measure_files.py --owned P [P ...] [--references R [R ...] | --reference-candidates R [R ...]]
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import roster_store  # noqa: E402

review_common = roster_store.review_common

# 基準（文字数）。値の出どころは DES-066 §3.15 の文章量の基準（参照用の文書の基準は暫定。同 §7 の TBD-003）。
# 140,749 字は、大きな対象で数えた「持ち分が全文読まれた単位の最大」であり、確かめられた最大である。
# 読まれなくなる上限ではない（超えたら割る向きの、安全側の値）。
OWNED_LIMIT_CHARS = 140749
# TBD-003 は暫定: 参照用の文書の基準は持ち分の基準と同じ値を文字数で使う。数と文字数のどちらが適切かは実測していない。
REFERENCES_LIMIT_CHARS = 140749


def _count(path, errors):
    """ファイルの文字数を返す。読めなければ errors へ理由を足して ``None``。"""
    try:
        return len(Path(path).read_bytes().decode("utf-8"))
    except UnicodeDecodeError:
        errors.append(f"UTF-8 として読めません: {path}")
    except OSError as exc:
        errors.append(f"読めません: {path} ({exc.strerror or exc})")
    return None


def cmd_measure(args):
    owned = args.owned
    preparing = args.reference_candidates is not None
    references = args.reference_candidates if preparing else args.references
    errors = []
    for label, values in (("owned", owned), ("references", references)):
        for value in roster_store.non_absolute(values):
            errors.append(f"{label} のパスが絶対パスではありません: {value}")
    if errors:
        return review_common.error(*errors)
    if preparing:
        owned_paths = {roster_store.normalize(path) for path in owned}
        references = [
            path
            for path in dict.fromkeys(map(roster_store.normalize, references))
            if path not in owned_paths
        ]

    files = []
    totals = {}
    for label, values in (("owned", owned), ("references", references)):
        total = 0
        for value in values:
            chars = _count(value, errors)
            if chars is None:
                continue
            files.append({"path": value, "chars": chars})
            total += chars
        totals[label] = total
    if errors:
        return review_common.error(*errors)

    result = {
        "files": files,
        "owned_chars": totals["owned"],
        "references_chars": totals["references"],
        "owned_over": totals["owned"] > OWNED_LIMIT_CHARS,
        "references_over": totals["references"] > REFERENCES_LIMIT_CHARS,
    }
    if preparing:
        result["references"] = references
    review_common.emit(result)
    return 0


def build_parser():
    parser = argparse.ArgumentParser()
    # nargs="*": 値なしのときも引数の誤り（2）にせず、空として扱う
    parser.add_argument("--owned", nargs="*", action="extend", required=True)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--references", nargs="*", action="extend", default=[])
    group.add_argument("--reference-candidates", nargs="*", action="extend")
    return parser


def run_cli(argv=None):
    return cmd_measure(build_parser().parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(run_cli())
