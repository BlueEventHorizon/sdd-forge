#!/usr/bin/env python3
"""単位の一覧（roster）の共通部品（DES-066 §3.14・§3.15）。

begin_units.py・add_unit.py と、一覧を読み書きする後続の script が、同じディレクトリから
import して使う（直接実行はしない）。置き場の解決、下書き・公開済みの一覧の読み書き、
``roster_id`` のディレクトリ名検査、パスの絶対化の検査と正規化を 1 か所に持つ。
"""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts" / "review"))
import review_common  # noqa: E402

DRAFT_FILE = "roster_draft.json"
ROSTER_FILE = "roster.json"


def invalid_roster_id(roster_id):
    """``roster_id`` がディレクトリ名 1 つでないときの理由を返す。正しければ ``None``。"""
    return review_common.invalid_dir_name("roster_id", roster_id)


def roster_dir(project_root, roster_id):
    """単位の一覧の置き場 ``<project_root>/.temp/forge/review/<roster_id>/`` を返す（実在は確かめない）。

    置き場は単位の依頼の置き場（``<review_id>/``）と同じ親にある。
    """
    return review_common.review_dir(project_root, roster_id)


def draft_path(project_root, roster_id):
    return roster_dir(project_root, roster_id) / DRAFT_FILE


def roster_path(project_root, roster_id):
    return roster_dir(project_root, roster_id) / ROSTER_FILE


def read_json(path):
    """一覧のファイルを読む。JSON object でなければ ``ValueError``、読めなければ ``OSError``。"""
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("units"), list):
        raise ValueError(f"{path.name} は配列 units を持つ JSON object ではありません")
    return data


def read_draft(project_root, roster_id):
    return read_json(draft_path(project_root, roster_id))


def write_draft(project_root, roster_id, draft):
    """下書きを 1 回の操作で置き換える（``review_common.publish_json``）。"""
    review_common.publish_json(draft_path(project_root, roster_id), draft)


def normalize(path):
    """絶対パスを ``os.path.normpath`` で正規化する（シンボリックリンクは解決しない）。"""
    return os.path.normpath(path)


def non_absolute(values):
    """絶対パスでない値を、渡された順に返す。"""
    return review_common.non_absolute(values)
