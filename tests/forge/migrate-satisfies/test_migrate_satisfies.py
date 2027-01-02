#!/usr/bin/env python3
"""migrate_satisfies.py（直書きを充足の宣言へ移す script）のテスト。

doc-link の check-satisfies と list-sections が返す結果と同じ形の、小さな結果ファイルを入力にする。

実行:
  python3 -m unittest discover -s tests/forge/migrate-satisfies -t . -p 'test_*.py' -v
"""

import io
import json
import os
import stat
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from tests import REPO_ROOT

sys.path.insert(
    0,
    str(REPO_ROOT / "plugins" / "forge" / "skills" / "migrate-satisfies" / "scripts"),
)
import migrate_satisfies  # noqa: E402

DOC_STRUCTURE = """\
specs:
  root_dirs:
    - "docs/specs/**/design/"
    - "docs/specs/**/requirements/"
  doc_types_map:
    "docs/specs/**/design/": design
    "docs/specs/**/requirements/": requirement
  patterns:
    target_glob: "**/*.md"
    exclude: []
"""

REQ_F = "docs/specs/f/requirements/REQ-001_f.md"
DES_F = "docs/specs/f/design/DES-001_f.md"
DES_F2 = "docs/specs/f/design/DES-004_f2.md"
DES_G = "docs/specs/g/design/DES-002_g.md"
# feature の階層を持たない置き場にある設計書
DES_TOP = "docs/specs/design/DES-003_top.md"

A, B, C = "dl-raaaa0", "dl-rbbbb0", "dl-rcccc0"
X, Y = "dl-dxxxx0", "dl-dyyyy0"


class _Case(unittest.TestCase):
    """要件の節 A・B・C と、設計書（f に 2 件、g に 1 件、feature の無いもの 1 件）を持つプロジェクト。"""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        (self.root / ".doc_structure.yaml").write_text(DOC_STRUCTURE, encoding="utf-8")
        self.sections = {}
        self.found = {}
        self.errors = []
        self.inputs = []
        self.output = self.root / ".temp/forge/x/requests.json"
        self.add(REQ_F, {A: [], B: [], C: []})
        self.add(DES_F, {X: [], Y: []})
        self.add(DES_F2, {"dl-d2xxx0": []})
        self.add(DES_G, {"dl-dgxxx0": []})
        self.add(DES_TOP, {"dl-dtxxx0": []})

    def add(self, path, satisfies, text=""):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="")
        self.sections[path] = satisfies
        self.found[path] = {"direct": [], "uncounted": [], "references": []}

    def mention(self, path, line, dlid, section_id, kind="direct"):
        item = {"dlid": dlid, "line": line, "section_id": section_id}
        if kind == "uncounted":
            item["reason"] = "inline_code"
        self.found[path][kind].append(item)

    def design(self, text, *mentions, path=DES_F, section_id=X, satisfies=(A, B, C)):
        """設計書の本文と直書き（行と識別子）を決める。その節は `satisfies` を宣言している。"""
        self.add(path, {section_id: list(satisfies)}, text)
        for line, dlid in mentions:
            self.mention(path, line, dlid, section_id)

    def read(self, path=DES_F):
        with open(self.root / path, encoding="utf-8", newline="") as handle:
            return handle.read()

    def write_json(self, name, value):
        path = self.root / name
        path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
        return path

    def _section(self, section_id, line):
        return {
            "section_id": section_id,
            "heading": f"見出し {section_id}",
            "level": 2,
            "start_line": line,
            "end_line": line,
            "is_leaf": True,
        }

    def satisfies_result(self):
        return {
            "changed": [],
            "documents": [
                {
                    "doc_link_id": None,
                    "path": path,
                    "requested": [path],
                    "sections": [
                        {
                            **self._section(section_id, line),
                            "satisfies": targets,
                            "satisfied_by": [],
                        }
                        for line, (section_id, targets) in enumerate(sections.items())
                    ],
                }
                for path, sections in self.sections.items()
            ],
            "errors": self.errors,
            "unconfirmed": [],
            "unexamined_documents": [],
            "unsearched_documents": [],
        }

    def sections_result(self):
        return {
            "documents": [
                {
                    "doc_link_id": None,
                    "path": path,
                    "requested": [path],
                    "sections": [
                        self._section(section_id, line)
                        for line, section_id in enumerate(sections)
                    ],
                    "direct_mentions": self.found[path]["direct"],
                    "reference_uses": self.found[path]["references"],
                    "uncounted_mentions": self.found[path]["uncounted"],
                }
                for path, sections in self.sections.items()
            ],
            "unexamined_documents": [],
        }

    def call(self, command, *target, satisfies=None, sections=None):
        self.inputs = [
            self.write_json("documents.json", list(self.sections)),
            self.write_json("satisfies.json", satisfies or self.satisfies_result()),
            self.write_json("sections.json", sections or self.sections_result()),
        ]
        documents, satisfies_file, sections_file = map(str, self.inputs)
        argv = [command, *(target or ("--all",)), "--project-root", str(self.root)]
        argv += ["--documents-file", documents, "--satisfies", satisfies_file]
        argv += ["--sections", sections_file]
        if command == "requests":
            argv += ["--output", str(self.output)]
        out = io.StringIO()
        with redirect_stdout(out):
            code = migrate_satisfies.run_cli(argv)
        return code, json.loads(out.getvalue())

    def succeed(self, command, *target):
        code, payload = self.call(command, *target)
        self.assertEqual(code, 0, payload)
        self.assertEqual(payload.pop("status"), "ok")
        for path in self.inputs:
            self.assertFalse(path.exists(), path)
        return payload

    def texts(self):
        return {path: self.read(path) for path in self.sections}

    def assert_stops(self, command, *expected, target=(), **results):
        """終了コード 1 で、`expected` を含む誤りを返し、文書が変わらず、渡したファイルが残ること。"""
        before = self.texts()
        code, payload = self.call(command, *target, **results)
        self.assertEqual(code, 1, payload)
        self.assertEqual(set(payload), {"status", "errors"})
        self.assertEqual(payload["status"], "error")
        for text in expected:
            self.assertTrue(
                any(text in error for error in payload["errors"]),
                f"{text} が {payload['errors']} に無い",
            )
        self.assertEqual(self.texts(), before)
        self.assertFalse(self.output.exists())
        for path in self.inputs:
            self.assertTrue(path.exists(), path)
        return payload["errors"]


class RequestsTest(_Case):
    def requests(self, *target):
        payload = self.succeed("requests", *target)
        self.assertEqual(payload["requests_file"], str(self.output))
        return payload["moved"], json.loads(self.output.read_text(encoding="utf-8"))

    def test_existing_targets_are_kept_before_the_added_ones(self):
        self.sections[DES_F][X] = [C, A]
        self.mention(DES_F, 3, A, X)
        self.mention(DES_F, 4, B, X)
        self.mention(DES_F, 5, B, X)
        self.assertEqual(
            self.requests(), (1, [{"section": X, "unconfirmed": [C, A, B]}])
        )

    def test_each_section_gets_its_own_mentions(self):
        self.mention(DES_F, 3, A, X)
        self.mention(DES_F, 4, B, X)
        self.mention(DES_F, 9, A, Y)
        self.assertEqual(
            self.requests(),
            (
                3,
                [
                    {"section": X, "unconfirmed": [A, B]},
                    {"section": Y, "unconfirmed": [A]},
                ],
            ),
        )

    def test_nothing_to_add_writes_an_empty_array(self):
        self.sections[DES_F][X] = [A]
        self.mention(DES_F, 3, A, X)
        self.assertEqual(self.requests(), (0, []))

    def test_feature_limits_the_designs(self):
        self.mention(DES_F, 3, A, X)
        self.mention(DES_G, 3, B, "dl-dgxxx0")
        self.mention(DES_TOP, 3, C, "dl-dtxxx0")
        moved, requests = self.requests("--feature", "f")
        self.assertEqual((moved, [r["section"] for r in requests]), (1, [X]))
        moved, requests = self.requests("--all")
        self.assertEqual(moved, 3)
        self.assertEqual(
            {r["section"] for r in requests}, {X, "dl-dgxxx0", "dl-dtxxx0"}
        )

    def test_documents_are_not_changed(self):
        self.design(f"本文（{A}）。\n", (1, A), satisfies=())
        self.requests()
        self.assertEqual(self.read(), f"本文（{A}）。\n")

    def test_mention_that_is_not_a_requirement_section_stops(self):
        self.mention(DES_F, 3, A, X)
        self.mention(DES_F, 7, "dl-dgxxx0", X)
        self.mention(DES_F, 8, "dl-nosuch", X)
        errors = self.assert_stops("requests", f"{DES_F}:7", f"{DES_F}:8")
        self.assertEqual(len(errors), 2, errors)

    def test_mention_outside_identified_sections_stops(self):
        self.mention(DES_F, 2, A, None)
        self.mention(DES_F, 3, A, "dl-docid0")
        self.assert_stops("requests", f"{DES_F}:2", f"{DES_F}:3")

    def test_bad_mention_of_another_feature_is_ignored(self):
        self.mention(DES_F, 3, A, X)
        self.mention(DES_G, 7, "dl-nosuch", "dl-dgxxx0")
        self.assertEqual(self.requests("--feature", "f")[0], 1)

    def test_unwritable_output_stops(self):
        self.mention(DES_F, 3, A, X)
        (self.root / "file").write_text("", encoding="utf-8")
        self.output = self.root / "file/requests.json"
        code, payload = self.call("requests")
        self.assertEqual(code, 1, payload)
        self.assertTrue(all(path.exists() for path in self.inputs))


class RemoveFormTest(_Case):
    def assert_removed(self, before, after, *mentions):
        self.design(before, *mentions)
        self.assertEqual(
            self.succeed("remove"),
            {"removed": len(mentions), "to_rewrite": [], "not_moved": []},
        )
        self.assertEqual(self.read(), after)

    def test_parentheses(self):
        self.assert_removed(
            f"選ぶ（{A}）。残す（理由）。\n", "選ぶ。残す（理由）。\n", (1, A)
        )

    def test_parentheses_with_several_identifiers(self):
        self.assert_removed(
            f"選ぶ（{A}・{B}、{C}）。\n", "選ぶ。\n", (1, A), (1, B), (1, C)
        )

    def test_several_parentheses_in_a_line(self):
        self.assert_removed(f"| a（{A}） | b（{B}） |\n", "| a | b |\n", (1, A), (1, B))

    def test_line_with_only_identifiers(self):
        self.assert_removed(f"前\n{A}・{B}\n後\n", "前\n後\n", (2, A), (2, B))

    def test_line_with_only_parentheses(self):
        self.assert_removed(f"前\n（{A}）\n後\n", "前\n後\n", (2, A))

    def test_blank_lines_around_a_removed_line_are_merged(self):
        self.assert_removed(
            f"前\n\n{A}\n\n{B}\n\n後\n\n\n終\n", "前\n\n後\n\n\n終\n", (3, A), (5, B)
        )

    def test_crlf_is_kept(self):
        self.assert_removed(
            f"前（{A}）\r\n\r\n{B}\r\n\r\n後\r\n", "前\r\n\r\n後\r\n", (1, A), (3, B)
        )

    def test_end_of_file_is_kept(self):
        self.assert_removed(f"前\n\n{A}\n", "前\n", (3, A))
        self.assert_removed(f"前\n\n{A}", "前", (3, A))
        self.assert_removed(f"前（{A}）", "前", (1, A))

    def test_link_to_the_same_section_in_the_line_remains(self):
        self.mention(DES_F, 1, A, X, kind="references")
        references = self.found[DES_F]["references"]
        self.design(f"[要件][{A}]に従う（{A}）。\n", (1, A))
        self.found[DES_F]["references"] = references
        self.assertEqual(self.succeed("remove")["removed"], 1)
        self.assertEqual(self.read(), f"[要件][{A}]に従う。\n")

    def test_file_mode_is_kept(self):
        self.design(f"本文（{A}）。\n", (1, A))
        os.chmod(self.root / DES_F, 0o640)
        self.succeed("remove")
        mode = stat.S_IMODE((self.root / DES_F).stat().st_mode)
        self.assertEqual(mode, 0o640)
        names = [p.name for p in (self.root / DES_F).parent.iterdir()]
        self.assertEqual(sorted(names), ["DES-001_f.md", "DES-004_f2.md"])


class RemoveRewriteTest(_Case):
    def assert_left(self, text, *mentions):
        self.design(text, *mentions)
        self.assertEqual(
            self.succeed("remove"),
            {
                "removed": 0,
                "to_rewrite": [
                    {"path": DES_F, "line": line, "dlid": dlid}
                    for line, dlid in mentions
                ],
                "not_moved": [],
            },
        )
        self.assertEqual(self.read(), text)

    def test_forms_inside_a_sentence(self):
        self.assert_left(
            f"{A} に従う。\n選ぶ（{B} による）。\n選ぶ({C})。\n- {A}\n",
            (1, A),
            (2, B),
            (3, C),
            (4, A),
        )

    def test_same_identifier_also_in_code(self):
        self.design(f"例 `（{A}）` を選ぶ（{A}）。\n", (1, A))
        self.mention(DES_F, 1, A, X, kind="uncounted")
        payload = self.succeed("remove")
        self.assertEqual(payload["to_rewrite"], [{"path": DES_F, "line": 1, "dlid": A}])
        self.assertEqual(payload["removed"], 0)
        self.assertEqual(self.read(), f"例 `（{A}）` を選ぶ（{A}）。\n")

    def test_identifier_not_reported_as_a_mention_is_kept(self):
        self.design(f"選ぶ（{A}・{B}）。\n", (1, A))
        self.assertEqual(len(self.succeed("remove")["to_rewrite"]), 1)
        self.assertEqual(self.read(), f"選ぶ（{A}・{B}）。\n")

    def test_parentheses_and_sentence_in_the_same_line(self):
        self.design(f"{A} に従う（{A}）。\n", (1, A))
        payload = self.succeed("remove")
        self.assertEqual(payload["removed"], 0)
        self.assertEqual(len(payload["to_rewrite"]), 1)
        self.assertEqual(self.read(), f"{A} に従う。\n")

    def test_line_number_after_removed_lines(self):
        self.design(f"前\n\n{A}\n\n{B} に従う。\n", (3, A), (5, B))
        payload = self.succeed("remove")
        self.assertEqual(payload["removed"], 1)
        self.assertEqual(payload["to_rewrite"], [{"path": DES_F, "line": 3, "dlid": B}])
        self.assertEqual(self.read().splitlines()[2], f"{B} に従う。")


class RemoveScopeTest(_Case):
    def test_document_with_an_unmoved_mention_is_not_changed(self):
        text = f"選ぶ（{A}）。\n決める（{B}）。\n"
        self.design(text, (1, A), (2, B), satisfies=(A,))
        self.design(f"本文（{C}）。\n", (1, C), path=DES_F2, section_id="dl-d2xxx0")
        self.assertEqual(
            self.succeed("remove"),
            {
                "removed": 1,
                "to_rewrite": [],
                "not_moved": [{"path": DES_F, "line": 2, "dlid": B}],
            },
        )
        self.assertEqual(self.read(), text)
        self.assertEqual(self.read(DES_F2), "本文。\n")

    def test_declaration_of_another_section_does_not_count(self):
        self.design(f"選ぶ（{A}）。\n", (1, A), satisfies=())
        self.sections[DES_F][Y] = [A]
        self.assertEqual(len(self.succeed("remove")["not_moved"]), 1)
        self.assertEqual(self.read(), f"選ぶ（{A}）。\n")

    def test_feature_limits_the_designs(self):
        text = f"選ぶ（{A}）。\n"
        self.design(text, (1, A))
        self.design(text, (1, A), path=DES_G, section_id="dl-dgxxx0")
        self.design(text, (1, A), path=DES_TOP, section_id="dl-dtxxx0")
        self.assertEqual(self.succeed("remove", "--feature", "f")["removed"], 1)
        self.assertEqual(self.read(DES_F), "選ぶ。\n")
        self.assertEqual(self.read(DES_G), text)
        self.assertEqual(self.read(DES_TOP), text)

    def test_changed_document_stops_before_any_document_is_written(self):
        self.design(f"選ぶ（{A}）。\n", (1, A))
        self.design(
            f"足した行\n選ぶ（{B}）。\n", (1, B), path=DES_F2, section_id="dl-d2xxx0"
        )
        self.assert_stops("remove", f"{DES_F2}:1")

    def test_document_shorter_than_the_result_stops(self):
        self.design("短い\n", (9, A))
        self.assert_stops("remove", f"{DES_F}:9")

    def test_unreadable_document_stops(self):
        self.design(f"選ぶ（{A}）。\n", (1, A))
        self.mention(DES_F2, 1, A, "dl-d2xxx0")
        (self.root / DES_F2).write_bytes(b"\xff\xfe")
        code, payload = self.call("remove")
        self.assertEqual(code, 1, payload)
        self.assertEqual(self.read(), f"選ぶ（{A}）。\n")

    def test_write_failure_reports_the_written_documents(self):
        self.design(f"選ぶ（{A}）。\n", (1, A))
        self.design(f"選ぶ（{A}）。\n", (1, A), path=DES_F2, section_id="dl-d2xxx0")
        real = os.replace

        def replace(source, target):
            if str(target).endswith("DES-004_f2.md"):
                raise OSError("書けない")
            real(source, target)

        with mock.patch.object(migrate_satisfies.os, "replace", replace):
            code, payload = self.call("remove")
        self.assertEqual(code, 1, payload)
        self.assertIn(DES_F2, payload["errors"][0])
        self.assertIn(DES_F, payload["errors"][1])
        self.assertEqual(self.read(DES_F2), f"選ぶ（{A}）。\n")
        self.assertEqual(list(self.root.rglob("*.tmp")), [])
        self.assertTrue(all(path.exists() for path in self.inputs))


class InputTest(_Case):
    def setUp(self):
        super().setUp()
        self.design(f"選ぶ（{A}）。\n", (1, A), satisfies=())

    def assert_both_stop(self, *expected, **kwargs):
        for command in ("requests", "remove"):
            with self.subTest(command=command):
                self.assert_stops(command, *expected, **kwargs)

    def test_declaration_error_stops(self):
        self.errors = [
            {
                "section_id": "dl-dgxxx0",
                "path": DES_G,
                "line": 2,
                "kind": "not_found",
                "dlid": "dl-nosuch",
                "message": "どこにも無い",
            }
        ]
        self.assert_both_stop(f"{DES_G}:2")

    def test_document_missing_from_a_result_stops(self):
        for name in ("satisfies", "sections"):
            result = getattr(self, f"{name}_result")()
            result["documents"] = [d for d in result["documents"] if d["path"] != DES_G]
            self.assert_both_stop(DES_G, **{name: result})

    def test_result_without_a_required_item_stops(self):
        for key in ("direct_mentions", "uncounted_mentions", "reference_uses"):
            result = self.sections_result()
            del result["documents"][0][key]
            self.assert_both_stop(key, sections=result)

    def test_feature_without_designs_stops(self):
        self.assert_both_stop("none", target=("--feature", "none"))

    def test_arguments_are_rejected(self):
        files = ["--documents-file", "d", "--satisfies", "s", "--sections", "n"]
        for argv in (
            ["remove", *files],
            ["remove", "--all", "--feature", "f", *files],
            ["requests", "--all", *files],
        ):
            with self.subTest(argv=argv), redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as caught:
                    migrate_satisfies.run_cli(argv)
                self.assertEqual(caught.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
