#!/usr/bin/env python3
"""持ち分と参照の文章量を数え、基準の超過を返す（DES-066 §3.15 M-02）。

持ち分は、各ファイルを UTF-8 で読み、文字数（``len`` の値。改行も 1 文字として数え、変換しない）を
数える。何も書かない（読み取りだけ）。

参照は、DLID（文書 ID・セクション ID）で指し、その行の範囲の文字数で数える。``--located-file``
に ``/forge:resolve-db-ids`` の結果のファイルを渡す。``--reference-ids`` で、数える DLID を選ぶ
（無ければ結果のファイルのすべて）。パスで指す参照は受け付けない。次のとおりに数える。

- 持ち分のファイルの中を指す DLID は除く（持ち分として全文を読むため）。残った DLID を
  ``reference_ids`` に入力順で返す
- 同じファイルの中で重なる範囲（親のセクションと子のセクションなど）は、まとめて 1 回だけ数える
- 位置を確かめられなかった DLID があれば、失敗する（数えられないものを 0 として進めない）

読めない（存在しない・ファイルでない・権限が無い）・UTF-8 でない・絶対パスでないものがあれば、
すべてを ``errors`` に並べて失敗する（部分的な結果は返さない）。

## 終了コード

| code | 意味                                                             |
| ---- | ---------------------------------------------------------------- |
| 0    | 数えた（標準出力に files・owned_chars・references_chars・超過）  |
| 1    | 区別のないエラー（標準出力の ``errors`` に理由）                 |
| 2    | 引数を受理できない（``argparse``。``--owned`` の指定が無い場合） |

Usage:
    python3 measure_files.py --owned P [P ...] \\
        [--project-root ROOT --located-file F [--reference-ids ID [ID ...]]]
"""

import argparse
import json
import os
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


def _load_located(path):
    """``/forge:resolve-db-ids`` の結果のファイルから ``items`` を読む。読めなければ ``ValueError``。"""
    try:
        data = json.loads(Path(path).read_bytes().decode("utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"DLID の解決結果のファイルを読めません: {path} ({exc})")
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise ValueError(
            f"DLID の解決結果のファイルが配列 items を持つ JSON object ではありません: {path}"
        )
    return data["items"]


def _select_items(items, wanted):
    """数える DLID の item を、指定の順（指定が無ければ結果の順）に返す。無い DLID は ``errors`` へ。"""
    by_id = {}
    for item in items:
        if isinstance(item, dict) and isinstance(item.get("dlid"), str):
            by_id.setdefault(item["dlid"], item)
    if wanted is None:
        return list(by_id.values()), []
    wanted = list(dict.fromkeys(wanted))
    errors = [
        f"DLID の解決結果に無い DLID です: {dlid}"
        for dlid in wanted
        if dlid not in by_id
    ]
    return [by_id[dlid] for dlid in wanted if dlid in by_id], errors


def _merge(ranges):
    """重なる・隣り合う行の範囲をまとめる。"""
    merged = []
    for start, end in sorted(ranges):
        if merged and start <= merged[-1][1] + 1:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return merged


def _measure_ids(project_root, items, owned, errors):
    """DLID で指す参照を数える。``(残った DLID, ファイルごとの文字数)`` を返す。"""
    owned_paths = {roster_store.normalize(path) for path in owned}
    kept = []
    ranges = {}
    for item in items:
        dlid = item["dlid"]
        located = (
            item.get("located") is True
            and isinstance(item.get("path"), str)
            and isinstance(item.get("start_line"), int)
            and isinstance(item.get("end_line"), int)
        )
        if not located:
            errors.append(f"位置を確かめられていない DLID です: {dlid}")
            continue
        path = roster_store.normalize(os.path.join(project_root, item["path"]))
        if path in owned_paths:
            continue
        kept.append(dlid)
        ranges.setdefault(path, []).append((item["start_line"], item["end_line"]))
    files = []
    for path, path_ranges in ranges.items():
        try:
            lines = Path(path).read_bytes().decode("utf-8").splitlines(keepends=True)
        except UnicodeDecodeError:
            errors.append(f"UTF-8 として読めません: {path}")
            continue
        except OSError as exc:
            errors.append(f"読めません: {path} ({exc.strerror or exc})")
            continue
        merged = _merge(path_ranges)
        chars = sum(len("".join(lines[start - 1 : end])) for start, end in merged)
        files.append(
            {"path": path, "chars": chars, "ranges": [list(r) for r in merged]}
        )
    return kept, files


def cmd_measure(args):
    owned = args.owned
    errors = [
        f"owned のパスが絶対パスではありません: {value}"
        for value in roster_store.non_absolute(owned)
    ]
    if (args.located_file is None) != (args.project_root is None):
        errors.append("--located-file と --project-root は、両方を渡してください")
    if args.reference_ids is not None and args.located_file is None:
        errors.append("--reference-ids には --located-file が要ります")
    if errors:
        return review_common.error(*errors)

    files = []
    owned_chars = 0
    for value in owned:
        chars = _count(value, errors)
        if chars is None:
            continue
        files.append({"path": value, "chars": chars})
        owned_chars += chars

    reference_ids = []
    id_files = []
    if args.located_file is not None:
        try:
            items = _load_located(args.located_file)
        except ValueError as exc:
            return review_common.error(*errors, str(exc))
        items, missing = _select_items(items, args.reference_ids)
        errors.extend(missing)
        reference_ids, id_files = _measure_ids(args.project_root, items, owned, errors)
    if errors:
        return review_common.error(*errors)

    references_chars = sum(entry["chars"] for entry in id_files)
    review_common.emit(
        {
            "files": files,
            "owned_chars": owned_chars,
            "references_chars": references_chars,
            "owned_over": owned_chars > OWNED_LIMIT_CHARS,
            "references_over": references_chars > REFERENCES_LIMIT_CHARS,
            "reference_ids": reference_ids,
            "reference_id_files": id_files,
        }
    )
    return 0


def build_parser():
    parser = argparse.ArgumentParser()
    # nargs="*": 値なしのときも引数の誤り（2）にせず、空として扱う
    parser.add_argument("--owned", nargs="*", action="extend", required=True)
    parser.add_argument("--project-root", default=None)
    parser.add_argument("--located-file", default=None)
    parser.add_argument("--reference-ids", nargs="*", action="extend", default=None)
    return parser


def run_cli(argv=None):
    return cmd_measure(build_parser().parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(run_cli())
