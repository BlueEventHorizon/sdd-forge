"""文書検索の参照検査の結果から、判断の要らないリンクの書き直しを行う。

`/forge:update-db-links` のローカル操作入口。書き直すのは、次の 3 つだけである。値はどれも、参照検査か
文書の現物が決めており、判断が要らない。

1. **title の無いリンクの定義への title の記入**: doc-link の参照検査（`check-links`）の明細ファイル
   （`detail_path`）のうち、`category` が `link_without_dlid` で、`kind` が `definition`、`suggested_title`
   があり、明細の行がその `target` を指す title の無い定義であるもの。定義の行の末尾に
   `"{suggested_title}"` を足す。`current_anchor` があれば、フラグメントも一緒に直す。ラベルが識別子で、
   `suggested_title` の識別子がラベルと異なるものは書かない（フラグメントがラベルの節を指しておらず、書くと
   ラベルと異なる参照が記録される）
2. **アンカーの不一致の修正**: `category` が `fragment_mismatch` で、`current_anchor` があり、明細の行が
   その `target` を指す title の有る定義であるもの。指し先の節は title の識別子で確定しているので、
   フラグメントを `current_anchor` へ直す（見出しの番号や文言を直したときに起きる）。title は書き換えない
3. **表示名の節番号の書き直し**: 1・2 でアンカーを直したリンクのうち、ラベルが節の識別子のものについて、
   その参照元の文書で、そのラベルの表示名の末尾の `§{番号}`（`[… §3.2][dl-…]`）を、指し先の見出しの今の番号へ
   書き直す。見出しの番号は文言と一緒にアンカーに入るので、番号が変われば必ずアンカーの不一致として検出される。
   指し先は、明細の `resolved_path` の文書で、行末がその識別子の見出しである。見出しに番号が無いときは書き直さない

既にある title は書き換えない。インラインリンク・パスの不一致・参照先が見つからないもの等は、
判断が要るので書き換えず、件数を返す。

## 出力（標準出力の JSON）

0 のとき:

- `written`: title を書いた定義の配列（`source_path`・`line`・`title`・`anchor_fixed`）
- `anchors_fixed`: アンカーを直した定義の配列（`source_path`・`line`・`anchor`）
- `display_numbers_updated`: 表示名の番号を直した箇所の配列（`source_path`・`line`・`from`・`to`）
- `skipped`: 書き換えなかった `link_without_dlid`・`fragment_mismatch` の配列（`source_path`・`line`・`reason`）
- `other_findings`: それ以外の検出事項の、`category` ごとの件数

1 のとき: `{"errors": [...]}`

## 終了コード

| code | 意味                                                                       |
| ---- | -------------------------------------------------------------------------- |
| 0    | 書き換えを終えた（書き換えが 0 件でも、書き換えなかったものがあっても 0）  |
| 1    | 区別のないエラー（明細を読めない・置き場の外・文書を読み書きできない 等）  |
| 2    | 引数を受理できない（`argparse`）                                           |
"""

import argparse
import collections
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
import markdown_sections  # noqa: E402

DETAIL_PLACE = Path(".temp") / "doc-link" / "check-links"
TARGET_CATEGORY = "link_without_dlid"
FRAGMENT_CATEGORY = "fragment_mismatch"
DEFINITION_KIND = "definition"
# `[ラベル]: 対象` に、任意で ` "title"` が続く行
DEFINITION_LINE = re.compile(r'^(\[[^\]]+\]:[ \t]+)(\S+)([ \t]+"[^"]*")?[ \t]*$')
# 表示名の末尾の `§{番号}` と、ラベル
SECTION_DISPLAY = re.compile(r"\[([^\]]*?§\s*)(\d+(?:\.\d+)*)\]\[([^\]]+)\]")
HEADING_NUMBER = re.compile(r"^(\d+(?:\.\d+)*)\.?\s")


class ApplyError(Exception):
    """書き換えを続けられない。"""


def _load_findings(project_root, detail_path):
    place = (project_root / DETAIL_PLACE).resolve()
    resolved = detail_path.resolve()
    if resolved.parent != place:
        raise ApplyError(
            f"明細ファイルは {place} の直下にある必要があります: {detail_path}"
        )
    try:
        raw = json.loads(resolved.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ApplyError(
            f"明細ファイルを読めません: {detail_path}（{exc.strerror or exc!r}）"
        )
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ApplyError(
            f"明細ファイルが JSON として読めません: {detail_path}（{exc}）"
        )
    findings = raw.get("findings") if isinstance(raw, dict) else None
    if not isinstance(findings, list) or not all(isinstance(f, dict) for f in findings):
        raise ApplyError(f"明細ファイルに findings 配列がありません: {detail_path}")
    return findings


def _new_target(target, current_anchor):
    if not current_anchor:
        return target
    return target.split("#", 1)[0] + "#" + current_anchor


def _matches_target(target, finding, source, project_root):
    """明細と同じ復号済みの宛先かを確かめる。書き戻すときは元のパス表記を使う。"""
    try:
        decoded = unquote(target, errors="strict")
        path = unquote(target.partition("#")[0], errors="strict")
    except UnicodeDecodeError:
        return False
    if decoded != finding.get("target"):
        return False
    resolved = finding.get("resolved_path")
    if isinstance(resolved, str):
        # 復号済みの `target` だけでは、パス中の `%23` とフラグメントの区切りを区別できない。
        # パスの無い宛先（`#…`）は、参照元の文書そのものを指す。
        destination = source.parent / path if path else source
        return destination.resolve() == (project_root / resolved).resolve()
    return target == decoded


def _plan(finding):
    """書き換えられるなら None、書き換えないなら理由を返す。"""
    if finding.get("kind") != DEFINITION_KIND:
        return "リファレンスリンクの定義ではない（インラインリンクは定義へ書き換える判断が要る）"
    if not finding.get("suggested_title"):
        reason = finding.get("suggested_title_unavailable_reason") or "不明"
        return f"title に書く値が示されていない（{reason}）"
    if not isinstance(finding.get("source_path"), str) or not isinstance(
        finding.get("line"), int
    ):
        return "明細に参照元のパスと行が無い"
    return None


class _Texts:
    """読んだ文書の行と、書き換えを持つ。書き換えは最後にまとめて書く。"""

    def __init__(self, project_root):
        self.root = project_root
        self.lines = {}
        self.returns = {}
        self.changed = set()

    def get(self, path, label):
        if path not in self.lines:
            try:
                raw = path.read_text(encoding="utf-8", newline="").split("\n")
            except (OSError, UnicodeDecodeError) as exc:
                raise ApplyError(f"{label}を読めません: {path}（{exc}）")
            # 行は CR を除いて持ち、書くときに戻す（行ごとの改行を変えないため）
            self.lines[path] = [line.removesuffix("\r") for line in raw]
            self.returns[path] = ["\r" if line.endswith("\r") else "" for line in raw]
        return self.lines[path]

    def set(self, path, index, line):
        self.lines[path][index] = line
        self.changed.add(path)

    def flush(self):
        for path in sorted(self.changed):
            try:
                pairs = zip(self.lines[path], self.returns[path])
                text = "\n".join(line + cr for line, cr in pairs)
                path.write_text(text, encoding="utf-8", newline="")
            except OSError as exc:
                raise ApplyError(
                    f"参照元を書けません: {path}（{exc.strerror or exc!r}）"
                )


def _skip(skipped, source, line, reason):
    skipped.append({"source_path": source, "line": line, "reason": reason})


def _definition_at(texts, project_root, source, line, skipped):
    """明細の行のリンクの定義を返す。使えなければ理由を `skipped` に足して None。"""
    path = (project_root / source).resolve()
    if project_root not in path.parents:
        _skip(skipped, source, line, "参照元がプロジェクトの外にある")
        return None, None, None
    lines = texts.get(path, "参照元")
    index = line - 1
    current = lines[index] if 0 <= index < len(lines) else None
    match = DEFINITION_LINE.match(current) if current is not None else None
    if match is None:
        _skip(skipped, source, line, "明細の行がリンクの定義ではない")
        return None, None, None
    return path, index, match


def _label(definition_head):
    """定義の行の先頭（`[ラベル]: `）からラベルを返す。"""
    return definition_head.strip().rstrip(":")[1:-1]


def _add_sync(sync, source_path, definition_head, finding):
    """アンカーが変わったリンクを、表示名の番号を確かめる対象に足す（ラベルが節の識別子のものだけ）。"""
    label = _label(definition_head)
    resolved = finding.get("resolved_path")
    if markdown_sections.IDENTIFIER.fullmatch(label) and isinstance(resolved, str):
        sync.add((source_path, label, resolved))


def _apply_findings(texts, project_root, findings, sync):
    written, anchors, skipped = [], [], []
    other = collections.Counter()
    for finding in findings:
        category = finding.get("category")
        source, line = finding.get("source_path"), finding.get("line")
        if category == TARGET_CATEGORY:
            reason = _plan(finding)
            if reason:
                _skip(skipped, source, line, reason)
                continue
            path, index, match = _definition_at(
                texts, project_root, source, line, skipped
            )
            if match is None:
                continue
            if match.group(3):
                _skip(skipped, source, line, "既に title がある（書き換えない）")
                continue
            if not _matches_target(match.group(2), finding, path, project_root):
                _skip(
                    skipped,
                    source,
                    line,
                    "明細の行の対象が、明細の target と一致しない",
                )
                continue
            label = _label(match.group(1))
            suggested = finding["suggested_title"].split()[-1]
            if markdown_sections.IDENTIFIER.fullmatch(label) and suggested != label:
                _skip(
                    skipped,
                    source,
                    line,
                    f"ラベルは識別子 {label} を指すが、リンク先が示す識別子は {suggested} である"
                    "（フラグメントがラベルの節を指していない）",
                )
                continue
            target = _new_target(match.group(2), finding.get("current_anchor"))
            title = finding["suggested_title"].replace('"', "")
            texts.set(path, index, f'{match.group(1)}{target} "{title}"')
            if target != match.group(2):
                _add_sync(sync, path, match.group(1), finding)
            written.append(
                {
                    "source_path": source,
                    "line": line,
                    "title": title,
                    "anchor_fixed": target != match.group(2),
                }
            )
        elif category == FRAGMENT_CATEGORY:
            anchor = finding.get("current_anchor")
            if finding.get("kind") not in (None, DEFINITION_KIND) or not anchor:
                _skip(
                    skipped,
                    source,
                    line,
                    "現在のアンカーが示されていない、または定義ではない",
                )
                continue
            if not isinstance(source, str) or not isinstance(line, int):
                _skip(skipped, source, line, "明細に参照元のパスと行が無い")
                continue
            path, index, match = _definition_at(
                texts, project_root, source, line, skipped
            )
            if match is None:
                continue
            if not match.group(3):
                _skip(
                    skipped,
                    source,
                    line,
                    "title が無い（指し先の節が識別子で確定していない）",
                )
                continue
            if not _matches_target(match.group(2), finding, path, project_root):
                _skip(
                    skipped,
                    source,
                    line,
                    "明細の行の対象が、明細の target と一致しない",
                )
                continue
            target = _new_target(match.group(2), anchor)
            texts.set(path, index, f"{match.group(1)}{target}{match.group(3)}")
            anchors.append({"source_path": source, "line": line, "anchor": anchor})
            _add_sync(sync, path, match.group(1), finding)
        else:
            other[str(category)] += 1
    return written, anchors, skipped, other


def _section_number(texts, target_path, dlid):
    """指し先の文書で、行末が `dlid` の見出しの番号を返す。無ければ None。"""
    try:
        lines = texts.get(target_path, "指し先の文書")
    except ApplyError:
        return None
    for section in markdown_sections.sections(lines):
        if section.identifier == dlid:
            found = HEADING_NUMBER.match(section.text)
            return found.group(1) if found else None
    return None


def _sync_display_numbers(texts, project_root, sync):
    """アンカーが変わったリンクについて、参照元の表示名の `§{番号}` を、指し先の見出しの今の番号へ直す。"""
    updated = []
    for source_path, label, resolved in sorted(sync):
        target = (project_root / resolved).resolve()
        current = _section_number(texts, target, label)
        if current is None:
            continue
        lines = texts.get(source_path, "参照元")
        fence = False
        for index, line in enumerate(lines):
            if markdown_sections.FENCE.match(line):
                fence = not fence
                continue
            if fence or DEFINITION_LINE.match(line):
                continue

            def replace(m, index=index):
                if m.group(3) != label or m.group(2) == current:
                    return m.group(0)
                updated.append(
                    {
                        "source_path": str(source_path.relative_to(project_root)),
                        "line": index + 1,
                        "from": m.group(2),
                        "to": current,
                    }
                )
                return f"[{m.group(1)}{current}][{label}]"

            new_line = SECTION_DISPLAY.sub(replace, line)
            if new_line != line:
                texts.set(source_path, index, new_line)
    return updated


def apply_titles(project_root, findings):
    """書き直しをすべて決めてから、まとめて書く。"""
    texts = _Texts(project_root)
    sync = set()
    written, anchors, skipped, other = _apply_findings(
        texts, project_root, findings, sync
    )
    updated = _sync_display_numbers(texts, project_root, sync)
    texts.flush()
    return {
        "written": written,
        "anchors_fixed": anchors,
        "display_numbers_updated": updated,
        "skipped": skipped,
        "other_findings": dict(sorted(other.items())),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="参照検査の結果から、判断の要らないリンクの書き直しを行う"
    )
    parser.add_argument("--project-root", required=True)
    parser.add_argument(
        "--detail", required=True, help="参照検査が返した明細ファイル（detail_path）"
    )
    args = parser.parse_args(argv)
    project_root = Path(args.project_root).resolve()
    try:
        result = apply_titles(
            project_root, _load_findings(project_root, Path(args.detail))
        )
    except ApplyError as exc:
        print(json.dumps({"errors": [str(exc)]}, ensure_ascii=False))
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
