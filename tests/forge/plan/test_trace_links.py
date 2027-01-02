#!/usr/bin/env python3
"""trace_links.py（要件・設計・計画の対応の検査）のテスト。

文書の本文は書かない。doc-link の check-satisfies と list-sections が返す結果と同じ形の、小さな結果
ファイルを入力にする。要件定義書と設計書は中身が空なので、判定できることが、本文を読んでいないことを示す。

実行:
  python3 -m unittest tests.forge.plan.test_trace_links -v
"""

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from tests import REPO_ROOT

sys.path.insert(0, str(REPO_ROOT / "plugins" / "forge" / "scripts" / "plan"))
import trace_links  # noqa: E402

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
REQ_G = "docs/specs/g/requirements/REQ-002_g.md"
DES_G = "docs/specs/g/design/DES-002_g.md"
# feature の階層を持たない置き場にある文書
REQ_TOP = "docs/specs/requirements/REQ-003_top.md"
DES_TOP = "docs/specs/design/DES-003_top.md"

OMISSIONS = (
    "requirement_omissions",
    "unsupported_design_sections",
    "design_omissions",
    "plan_omissions",
)


def section(section_id, heading, line, leaf=True, satisfies=()):
    return {
        "section_id": section_id,
        "heading": heading,
        "level": 2 if leaf else 1,
        "start_line": line,
        "end_line": line + 1,
        "is_leaf": leaf,
        "satisfies": list(satisfies),
        "satisfied_by": [],
    }


def review_item(path, section_id, target, **extra):
    """`changed`・`unconfirmed` の要素。"""
    return {
        "section_id": section_id,
        "path": path,
        "line": 4,
        "target": target,
        **extra,
    }


def changed_item(path, section_id, target):
    return review_item(path, section_id, target, record="7081c2", current="7178f4")


def error_item(path, section_id, kind, dlid, message):
    return {
        "section_id": section_id,
        "path": path,
        "line": 2,
        "kind": kind,
        "dlid": dlid,
        "message": message,
    }


def ids(sections):
    return [s["id"] for s in sections]


class _Case(unittest.TestCase):
    """feature f と g の文書を持つプロジェクト。

    - f の要件: 章 dl-rfdoc0 の下に dl-rfaaa0・dl-rfbbb0。f の設計: 章 dl-dfdoc0 の下に
      dl-dfxxx0（dl-rfaaa0 を満たす）・dl-dfyyy0（dl-rfbbb0 を満たす）
    - g の要件: dl-rgaaa0。g の設計: dl-dgxxx0（dl-rgaaa0 を満たす）
    """

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        (self.root / ".doc_structure.yaml").write_text(DOC_STRUCTURE, encoding="utf-8")
        self.sections = {}
        self.mentions = {}
        self.changed = []
        self.unconfirmed = []
        self.errors = []
        self.plan_args = []
        self.inputs = []
        self.add(
            REQ_F,
            section("dl-rfdoc0", "要件 f", 1, leaf=False),
            section("dl-rfaaa0", "A", 3),
            section("dl-rfbbb0", "B", 5),
        )
        self.add(
            DES_F,
            section("dl-dfdoc0", "設計 f", 1, leaf=False),
            section("dl-dfxxx0", "X", 3, satisfies=["dl-rfaaa0"]),
            section("dl-dfyyy0", "Y", 5, satisfies=["dl-rfbbb0"]),
        )
        self.add(REQ_G, section("dl-rgaaa0", "G の A", 1))
        self.add(DES_G, section("dl-dgxxx0", "G の X", 1, satisfies=["dl-rgaaa0"]))

    def add(self, path, *sections):
        """中身の空の文書を置き、その文書の結果の節を決める。"""
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("", encoding="utf-8")
        self.sections[path] = list(sections)
        self.mentions[path] = []

    def set_satisfies(self, path, section_id, *targets):
        for item in self.sections[path]:
            if item["section_id"] == section_id:
                item["satisfies"] = list(targets)

    def mention(self, path, dlid):
        self.mentions[path].append({"dlid": dlid, "line": 4, "section_id": None})

    def use_plan(self, *design_section_ids):
        task = {"task_id": "TASK-001", "design_section_ids": list(design_section_ids)}
        plan = self.write_json("plan.json", {"tasks": [task]})
        self.plan_args = ["--plan-path", str(plan)]

    def satisfies_result(self):
        return {
            "changed": self.changed,
            "documents": [
                {
                    "doc_link_id": None,
                    "path": path,
                    "requested": [path],
                    "sections": sections,
                }
                for path, sections in self.sections.items()
            ],
            "errors": self.errors,
            "unconfirmed": self.unconfirmed,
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
                        {
                            key: value
                            for key, value in item.items()
                            if key not in ("satisfies", "satisfied_by")
                        }
                        for item in sections
                    ],
                    "direct_mentions": self.mentions[path],
                    "reference_uses": [],
                    "uncounted_mentions": [],
                }
                for path, sections in self.sections.items()
            ],
            "unexamined_documents": [],
        }

    def write_json(self, name, value):
        path = self.root / name
        path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
        return path

    def run_cli(self, *argv):
        out = io.StringIO()
        with redirect_stdout(out):
            code = trace_links.run_cli([*argv, "--project-root", str(self.root)])
        return code, json.loads(out.getvalue())

    def prepare(self, satisfies=None, sections=None):
        """今の状態から、report に渡す 3 つのファイルを書く。"""
        documents = self.root / "documents.json"
        code, payload = self.run_cli("documents", "--output", str(documents))
        self.assertEqual(code, 0, payload)
        self.inputs = [
            documents,
            self.write_json("satisfies.json", satisfies or self.satisfies_result()),
            self.write_json("sections.json", sections or self.sections_result()),
        ]

    def call_report(self, *target):
        documents, satisfies, sections = map(str, self.inputs)
        return self.run_cli(
            "report",
            *(target or ("--feature", "f")),
            "--documents-file",
            documents,
            "--satisfies",
            satisfies,
            "--sections",
            sections,
            *self.plan_args,
        )

    def report(self, *target):
        self.prepare()
        code, payload = self.call_report(*target)
        self.assertEqual(code, 0, payload)
        self.assertEqual(payload["status"], "ok")
        return payload

    def assert_stops(self, *expected, target=()):
        """終了コード 1 で、`expected` の各文字列を含む誤りを返し、ファイルが残ること。"""
        code, payload = self.call_report(*target)
        self.assertEqual(code, 1, payload)
        self.assertEqual(payload["status"], "error")
        self.assertEqual(set(payload), {"status", "errors"})
        for text in expected:
            self.assertTrue(
                any(text in error for error in payload["errors"]),
                f"{text} が {payload['errors']} に無い",
            )
        for path in self.inputs:
            self.assertTrue(path.exists(), path)
        return payload["errors"]


class DocumentsTest(_Case):
    def setUp(self):
        super().setUp()
        self.output = self.root / ".temp/forge/x/documents.json"

    def documents(self):
        return self.run_cli("documents", "--output", str(self.output))

    def test_writes_requirements_and_designs_of_all_features(self):
        (self.root / "docs/specs/f/plan").mkdir()
        (self.root / "docs/specs/f/plan/note.md").write_text("", encoding="utf-8")
        code, payload = self.documents()
        self.assertEqual(code, 0)
        self.assertEqual(payload, {"status": "ok", "documents_file": str(self.output)})
        self.assertEqual(
            sorted(json.loads(self.output.read_text(encoding="utf-8"))),
            sorted([REQ_F, DES_F, REQ_G, DES_G]),
        )

    def test_missing_doc_structure_is_an_error(self):
        (self.root / ".doc_structure.yaml").unlink()
        code, payload = self.documents()
        self.assertEqual(code, 1)
        self.assertIn(".doc_structure.yaml", payload["errors"][0])
        self.assertFalse(self.output.exists())

    def test_no_documents_is_an_error(self):
        for path in self.sections:
            (self.root / path).unlink()
        code, payload = self.documents()
        self.assertEqual(code, 1)
        self.assertTrue(payload["errors"])
        self.assertFalse(self.output.exists())


class OmissionTest(_Case):
    def test_no_omissions(self):
        self.use_plan("dl-dfxxx0", "dl-dfyyy0")
        self.assertEqual(
            self.report(),
            {
                "status": "ok",
                "migration_required": [],
                "requirement_omissions": [],
                "unsupported_design_sections": [],
                "design_omissions": [],
                "plan_omissions": [],
                "reviews": [],
            },
        )

    def test_requirement_omission(self):
        self.set_satisfies(DES_F, "dl-dfyyy0", "dl-rfaaa0")
        self.assertEqual(
            self.report()["requirement_omissions"],
            [{"id": "dl-rfbbb0", "path": REQ_F, "heading": "B"}],
        )

    def test_unsupported_design_section(self):
        self.set_satisfies(DES_F, "dl-dfyyy0")
        self.assertEqual(
            self.report()["unsupported_design_sections"],
            [{"id": "dl-dfyyy0", "path": DES_F, "heading": "Y"}],
        )

    def test_design_and_plan_omission(self):
        self.use_plan("dl-dfxxx0")
        result = self.report()
        self.assertEqual(
            result["design_omissions"],
            [{"id": "dl-dfyyy0", "path": DES_F, "heading": "Y"}],
        )
        self.assertEqual(
            result["plan_omissions"],
            [{"id": "dl-rfbbb0", "path": REQ_F, "heading": "B"}],
        )

    def test_requirement_covered_through_one_of_its_design_sections(self):
        self.set_satisfies(DES_F, "dl-dfyyy0", "dl-rfaaa0", "dl-rfbbb0")
        self.use_plan("dl-dfyyy0")
        result = self.report()
        self.assertEqual(ids(result["design_omissions"]), ["dl-dfxxx0"])
        self.assertEqual(result["plan_omissions"], [])

    def test_requirement_omission_is_not_repeated_as_plan_omission(self):
        self.set_satisfies(DES_F, "dl-dfyyy0")
        self.use_plan("dl-dfxxx0", "dl-dfyyy0")
        result = self.report()
        self.assertEqual(ids(result["requirement_omissions"]), ["dl-rfbbb0"])
        self.assertEqual(result["plan_omissions"], [])

    def test_without_plan(self):
        result = self.report()
        self.assertIsNone(result["design_omissions"])
        self.assertIsNone(result["plan_omissions"])

    def test_design_of_another_feature_satisfies_the_requirement(self):
        self.set_satisfies(DES_F, "dl-dfyyy0", "dl-rgaaa0")
        self.set_satisfies(DES_G, "dl-dgxxx0", "dl-rfbbb0")
        self.use_plan("dl-dgxxx0", "dl-dfxxx0", "dl-dfyyy0")
        result = self.report()
        self.assertEqual(result["requirement_omissions"], [])
        self.assertEqual(result["plan_omissions"], [])
        # 別の feature の要件を満たす節も、要件のある設計である
        self.assertEqual(result["unsupported_design_sections"], [])

    def test_other_feature_omissions_are_not_reported(self):
        self.set_satisfies(DES_G, "dl-dgxxx0")
        result = self.report()
        self.assertEqual(result["requirement_omissions"], [])
        self.assertEqual(result["unsupported_design_sections"], [])

    def test_parent_requirement_does_not_cover_its_children(self):
        self.set_satisfies(DES_F, "dl-dfyyy0", "dl-rfdoc0")
        self.assertEqual(ids(self.report()["requirement_omissions"]), ["dl-rfbbb0"])

    def test_declaration_in_a_requirement_document_does_not_count(self):
        self.set_satisfies(DES_F, "dl-dfyyy0", "dl-rfaaa0")
        self.set_satisfies(REQ_G, "dl-rgaaa0", "dl-rfbbb0")
        self.assertEqual(ids(self.report()["requirement_omissions"]), ["dl-rfbbb0"])


class TargetTest(_Case):
    def add_top(self):
        self.add(REQ_TOP, section("dl-rtaaa0", "上", 1))
        self.add(DES_TOP, section("dl-dtxxx0", "上の設計", 1))

    def test_all_covers_every_document(self):
        self.add_top()
        self.set_satisfies(DES_G, "dl-dgxxx0")
        result = self.report("--all")
        self.assertEqual(
            sorted(ids(result["requirement_omissions"])), ["dl-rgaaa0", "dl-rtaaa0"]
        )
        self.assertEqual(
            sorted(ids(result["unsupported_design_sections"])),
            ["dl-dgxxx0", "dl-dtxxx0"],
        )

    def test_scope_paths_add_documents_without_a_feature(self):
        self.add_top()
        self.assertEqual(self.report()["requirement_omissions"], [])
        result = self.report(
            "--feature", "f", "--scope-paths", REQ_TOP, str(self.root / DES_TOP)
        )
        self.assertEqual(ids(result["requirement_omissions"]), ["dl-rtaaa0"])
        self.assertEqual(ids(result["unsupported_design_sections"]), ["dl-dtxxx0"])

    def test_scope_paths_do_not_add_documents_of_another_feature(self):
        self.set_satisfies(DES_G, "dl-dgxxx0")
        result = self.report("--feature", "f", "--scope-paths", REQ_G, DES_G)
        self.assertEqual(result["requirement_omissions"], [])
        self.assertEqual(result["unsupported_design_sections"], [])

    def test_unknown_scope_path_stops(self):
        absent = "docs/specs/f/design/DES-099_absent.md"
        self.prepare()
        self.assert_stops(absent, target=("--feature", "f", "--scope-paths", absent))

    def test_feature_without_documents_stops(self):
        self.prepare()
        self.assert_stops("none", target=("--feature", "none"))

    def test_feature_with_only_designs_is_accepted(self):
        self.add("docs/specs/h/design/DES-004_h.md", section("dl-dhxxx0", "H", 1))
        result = self.report("--feature", "h")
        self.assertEqual(ids(result["unsupported_design_sections"]), ["dl-dhxxx0"])

    def test_arguments_are_rejected(self):
        files = ["--documents-file", "d", "--satisfies", "s", "--sections", "n"]
        for target in (
            [],
            ["--feature", "f", "--all"],
            ["--all", "--scope-paths", "x"],
        ):
            with self.subTest(target=target), redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as caught:
                    trace_links.run_cli(["report", *target, *files])
                self.assertEqual(caught.exception.code, 2)


class MigrationTest(_Case):
    def test_direct_mention_in_the_feature_design_hides_the_omissions(self):
        # 指す先によらず、1 件でもあれば移行が要る
        self.mention(DES_F, "dl-nosuch")
        self.use_plan("dl-dfxxx0")
        result = self.report()
        self.assertEqual(result["migration_required"], [DES_F])
        for key in OMISSIONS:
            self.assertIsNone(result[key], key)

    def test_other_design_that_mentions_the_feature_requirement(self):
        self.mention(DES_G, "dl-rfaaa0")
        result = self.report()
        self.assertEqual(result["migration_required"], [DES_G])
        self.assertIsNone(result["requirement_omissions"])

    def test_other_design_that_mentions_something_else_is_ignored(self):
        self.mention(DES_G, "dl-rgaaa0")
        result = self.report()
        self.assertEqual(result["migration_required"], [])
        self.assertEqual(result["requirement_omissions"], [])

    def test_all_covers_every_design(self):
        self.mention(DES_G, "dl-nosuch")
        self.assertEqual(self.report("--all")["migration_required"], [DES_G])

    def test_mention_in_a_requirement_document_is_ignored(self):
        self.mention(REQ_F, "dl-rgaaa0")
        self.assertEqual(self.report()["migration_required"], [])

    def test_reviews_are_returned_with_migration_required(self):
        self.mention(DES_F, "dl-rfaaa0")
        self.unconfirmed = [review_item(DES_F, "dl-dfxxx0", "dl-rfaaa0")]
        result = self.report()
        self.assertEqual(result["migration_required"], [DES_F])
        self.assertEqual(len(result["reviews"]), 1)


class ReviewTest(_Case):
    def reviewed(self, *target):
        return [r["design_section"]["id"] for r in self.report(*target)["reviews"]]

    def test_changed_and_unconfirmed(self):
        self.changed = [changed_item(DES_F, "dl-dfxxx0", "dl-rfaaa0")]
        self.unconfirmed = [review_item(DES_F, "dl-dfyyy0", "dl-rfbbb0")]
        result = self.report()
        self.assertEqual(
            result["reviews"],
            [
                {
                    "design_section": {
                        "id": "dl-dfxxx0",
                        "path": DES_F,
                        "heading": "X",
                    },
                    "requirement_section": {
                        "id": "dl-rfaaa0",
                        "path": REQ_F,
                        "heading": "A",
                    },
                    "reason": "changed",
                },
                {
                    "design_section": {
                        "id": "dl-dfyyy0",
                        "path": DES_F,
                        "heading": "Y",
                    },
                    "requirement_section": {
                        "id": "dl-rfbbb0",
                        "path": REQ_F,
                        "heading": "B",
                    },
                    "reason": "unconfirmed",
                },
            ],
        )
        # 未確認の対応も、対応として数える
        self.assertEqual(result["requirement_omissions"], [])

    def test_reviews_of_another_feature_appear_only_with_all(self):
        self.changed = [changed_item(DES_G, "dl-dgxxx0", "dl-rgaaa0")]
        self.assertEqual(self.reviewed(), [])
        self.assertEqual(self.reviewed("--all"), ["dl-dgxxx0"])

    def test_unconfirmed_declaration_in_a_parent_section_is_accepted(self):
        self.set_satisfies(DES_F, "dl-dfdoc0", "dl-rfaaa0")
        self.unconfirmed = [review_item(DES_F, "dl-dfdoc0", "dl-rfaaa0")]
        self.assertEqual(self.reviewed(), ["dl-dfdoc0"])

    def test_review_without_its_declaration_stops(self):
        self.changed = [changed_item(DES_F, "dl-dfxxx0", "dl-rfbbb0")]
        self.prepare()
        self.assert_stops("dl-rfbbb0")


class StopTest(_Case):
    def without(self, name, path):
        """`path` の文書を除いた結果を返す。"""
        result = getattr(self, f"{name}_result")()
        result["documents"] = [d for d in result["documents"] if d["path"] != path]
        return result

    def test_document_missing_from_either_result(self):
        for name in ("satisfies", "sections"):
            with self.subTest(result=name):
                self.prepare(**{name: self.without(name, DES_G)})
                self.assert_stops(DES_G)

    def test_unexamined_document_in_either_result(self):
        for name in ("satisfies", "sections"):
            with self.subTest(result=name):
                result = self.without(name, REQ_F)
                result["unexamined_documents"] = [
                    {
                        "requested": REQ_F,
                        "reason": "unreadable",
                        "message": "UTF-8 として読めない",
                    }
                ]
                self.prepare(**{name: result})
                errors = self.assert_stops(REQ_F, "UTF-8 として読めない")
                # 欠けた文書の要件を指す宣言を、誤りとして重ねない
                self.assertEqual(len(errors), 1, errors)

    def test_document_added_after_the_list_was_written(self):
        self.prepare()
        added = "docs/specs/f/design/DES-005_new.md"
        (self.root / added).write_text("", encoding="utf-8")
        self.assert_stops(added)

    def test_declaration_error_of_any_document(self):
        self.set_satisfies(DES_G, "dl-dgxxx0", "dl-nosuch")
        self.errors = [
            error_item(DES_G, "dl-dgxxx0", "not_found", "dl-nosuch", "どこにも無い")
        ]
        self.prepare()
        errors = self.assert_stops(f"{DES_G}:2")
        self.assertEqual(len(errors), 1, errors)

    def test_declaration_that_points_to_a_design_section(self):
        self.set_satisfies(DES_F, "dl-dfyyy0", "dl-dgxxx0")
        self.prepare()
        self.assert_stops(f"{DES_F}:5")

    def test_recorded_declaration_in_a_parent_section(self):
        self.set_satisfies(DES_F, "dl-dfdoc0", "dl-rfaaa0")
        self.prepare()
        self.assert_stops(f"{DES_F}:1")

    def test_heading_without_identifier(self):
        self.sections[REQ_F].append(section(None, "名無しの要件", 7))
        self.sections[DES_F].append(section(None, "名無しの設計", 9, leaf=False))
        self.prepare()
        self.assert_stops(f"{REQ_F}:7", f"{DES_F}:9")

    def test_heading_without_identifier_in_another_feature_is_ignored(self):
        self.sections[DES_G].append(section(None, "名無し", 7))
        self.report()

    def test_all_errors_are_returned(self):
        self.sections[REQ_F].append(section(None, "名無し", 7))
        self.set_satisfies(DES_F, "dl-dfyyy0", "dl-dgxxx0")
        self.errors = [
            error_item(DES_G, "dl-dgxxx0", "misplaced", None, "置き場が違う")
        ]
        self.prepare()
        self.assert_stops(f"{REQ_F}:7", f"{DES_F}:5", f"{DES_G}:2")
        self.prepare(sections=self.without("sections", REQ_G))
        self.assert_stops(f"{REQ_F}:7", f"{DES_G}:2", REQ_G)

    def test_unreadable_input(self):
        for index in range(3):
            with self.subTest(index=index):
                self.prepare()
                self.inputs[index].write_text("{", encoding="utf-8")
                self.assert_stops(self.inputs[index].name)

    def test_input_without_a_required_item(self):
        satisfies = self.satisfies_result()
        del satisfies["unconfirmed"]
        sections = self.sections_result()
        del sections["documents"][0]["direct_mentions"]
        self.prepare(satisfies=satisfies, sections=sections)
        self.assert_stops("unconfirmed", "direct_mentions")

    def test_plan_without_a_required_item(self):
        plan = self.write_json("plan.json", {"tasks": [{"task_id": "TASK-001"}]})
        self.plan_args = ["--plan-path", str(plan)]
        self.prepare()
        self.assert_stops("design_section_ids")

    def test_unreadable_plan(self):
        self.plan_args = ["--plan-path", str(self.root / "absent.json")]
        self.prepare()
        self.assert_stops("absent.json")


class CleanupTest(_Case):
    def test_inputs_are_removed_on_success_and_the_plan_remains(self):
        self.use_plan("dl-dfxxx0", "dl-dfyyy0")
        self.report()
        for path in self.inputs:
            self.assertFalse(path.exists(), path)
        self.assertTrue((self.root / "plan.json").exists())


if __name__ == "__main__":
    unittest.main()
