#!/usr/bin/env python3
"""collect_required_reading.py（必読収集の土台 RD-01）の契約テスト。

入力は、doc-link の read-sections・check-satisfies・list-sections が返す結果と同じ形の、小さな結果
ファイルである。設計書と要件定義書には本文を書かない。結果を返せることが、本文を読んでいないことを示す。
"""

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from tests import REPO_ROOT

sys.path.insert(
    0,
    str(REPO_ROOT / "plugins" / "forge" / "skills" / "start-implement" / "scripts"),
)
import collect_required_reading as crr  # noqa: E402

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

DES = "docs/specs/f/design/DES-001_x_design.md"
DES_BASIC = "docs/specs/f/design/DES-002_basic_design.md"
DES_G = "docs/specs/g/design/DES-003_other_design.md"
REQ = "docs/specs/f/requirements/REQ-001_x_spec.md"
REQ_BASIC = "docs/specs/f/requirements/REQ-002_basic_spec.md"
REQ_G = "docs/specs/g/requirements/REQ-003_other_spec.md"
ADR = "docs/specs/f/adr/ADR-001.md"
GLOSSARY = "docs/specs/glossary/REQ-009_glossary.md"


def doc_section(section_id, start, end, satisfies=(), leaf=True):
    """check-satisfies の結果の節。"""
    return {
        "section_id": section_id,
        "heading": section_id,
        "start_line": start,
        "end_line": end,
        "is_leaf": leaf,
        "satisfies": list(satisfies),
    }


def location(dlid, path, start=1, end=1, kind="section"):
    """read-sections の結果の 1 件。"""
    return {
        "dlid": dlid,
        "kind": kind,
        "path": path,
        "heading": f"{dlid} の見出し" if kind == "section" else None,
        "start_line": start,
        "end_line": end,
    }


def placed(dlid, path, start=1, end=1):
    """結果の節の位置。"""
    return {
        "id": dlid,
        "path": path,
        "heading": f"{dlid} の見出し",
        "start_line": start,
        "end_line": end,
    }


def ids(sections):
    return [s["id"] for s in sections]


class _Case(unittest.TestCase):
    """feature f の設計書 DES は、次の節を持つ。

    - 章 dl-chap00（1〜30 行目）
      - dl-desa00（3〜10 行目）: dl-req001 を満たすと宣言し、本文で dl-req002・ADR（文書）にリンクする
      - dl-desb00（11〜30 行目）: dl-req003 を満たすと宣言し、本文で dl-oth001 にリンクする
    """

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        (self.root / ".doc_structure.yaml").write_text(DOC_STRUCTURE, encoding="utf-8")
        for path in (DES, DES_G, REQ, REQ_G, ADR, GLOSSARY):
            self.write(path)
        self.write(DES_BASIC, "---\nspec_type: design_basic\n---\n")
        self.write(REQ_BASIC, "---\nspec_type: requirement_basic\n---\n")
        self.sections = {
            DES: [
                doc_section("dl-chap00", 1, 30, leaf=False),
                doc_section("dl-desa00", 3, 10, ["dl-req001"]),
                doc_section("dl-desb00", 11, 30, ["dl-req003"]),
            ],
            DES_BASIC: [],
            DES_G: [],
        }
        self.uses = {
            DES: [(5, "dl-req002"), (10, "dl-adr001"), (11, "dl-oth001")],
            DES_BASIC: [],
            DES_G: [],
        }
        self.mentions = {DES: [], DES_BASIC: [], DES_G: []}
        self.errors = []
        self.items = {
            item["dlid"]: item
            for item in (
                location("dl-chap00", DES, 1, 30),
                location("dl-desa00", DES, 3, 10),
                location("dl-desb00", DES, 11, 30),
                location("dl-req001", REQ, 3, 6),
                location("dl-req002", REQ, 7, 9),
                location("dl-req003", REQ, 10, 12),
                location("dl-adr001", ADR, 1, 20, kind="document"),
                location("dl-oth001", DES_G, 4, 8),
                location("dl-glo001", GLOSSARY, 1, 9, kind="document"),
            )
        }
        self.unresolved = {}
        self.task = {
            "task_id": "TASK-001",
            "title": "x",
            "priority": 50,
            "status": "pending",
            "design_section_ids": ["dl-desa00"],
            "depends_on": [],
            "group_id": None,
            "build_check": "per_task",
            "description": ["x"],
            "acceptance_criteria": None,
            "required_documents": [],
            "required_files": [],
        }
        self.plan = {"tasks": [self.task]}
        self.documents = self.root / ".temp" / "documents.json"
        self.passed = []
        self.resolved_files = []

    def write(self, rel, text=""):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return rel

    def write_json(self, name, value):
        path = self.root / name
        path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
        return path

    def satisfies_result(self):
        return {
            "documents": [
                {"path": path, "requested": [path], "sections": sections}
                for path, sections in self.sections.items()
            ],
            "changed": [],
            "unconfirmed": [],
            "errors": self.errors,
            "unexamined_documents": [],
        }

    def sections_result(self):
        return {
            "documents": [
                {
                    "path": path,
                    "requested": [path],
                    "direct_mentions": [
                        {"dlid": dlid, "line": line, "section_id": None}
                        for line, dlid in self.mentions[path]
                    ],
                    "reference_uses": [
                        {"dlid": dlid, "line": line, "section_id": None}
                        for line, dlid in self.uses[path]
                    ],
                }
                for path in self.sections
            ],
            "unexamined_documents": [],
        }

    def resolve(self, *identifiers):
        """read-sections の代わり。返した識別子の位置を書いたファイルを、渡すものに加える。"""
        value = {
            "items": [self.items[i] for i in identifiers if i not in self.unresolved],
            "unresolved": [
                {"dlid": i, "reason": "not_found", "message": self.unresolved[i]}
                for i in identifiers
                if i in self.unresolved
            ],
        }
        name = f"resolved-{len(self.resolved_files)}.json"
        self.resolved_files.append(self.write_json(name, value))

    def run_cli(self, *argv):
        plan = self.write_json("plan.json", self.plan)
        out = io.StringIO()
        with redirect_stdout(out):
            code = crr.run_cli(
                [
                    "--plan-path",
                    str(plan),
                    "--task-id",
                    "TASK-001",
                    "--project-root",
                    str(self.root),
                    "--documents-file",
                    str(self.documents),
                    *argv,
                ]
            )
        return code, json.loads(out.getvalue())

    def first(self):
        code, payload = self.run_cli()
        self.assertEqual(code, 0, payload)
        return payload

    def later(self, satisfies=None, sections=None):
        """2 回目・3 回目の呼び出し。"""
        results = (
            self.write_json("satisfies.json", satisfies or self.satisfies_result()),
            self.write_json("sections.json", sections or self.sections_result()),
        )
        self.passed = [self.documents, *results, *self.resolved_files]
        argv = ["--satisfies", str(results[0]), "--sections", str(results[1])]
        for path in self.resolved_files:
            argv += ["--resolved-file", str(path)]
        return self.run_cli(*argv)

    def second(self):
        self.resolve(*self.first()["ids_to_resolve"])
        code, payload = self.later()
        self.assertEqual(code, 0, payload)
        return payload

    def collect(self):
        """結果が返るまで呼ぶ。"""
        payload = self.second()
        if payload["ids_to_resolve"]:
            self.resolve(*payload["ids_to_resolve"])
            code, payload = self.later()
            self.assertEqual(code, 0, payload)
        self.assertEqual(payload["ids_to_resolve"], [])
        return payload

    def assert_problem(self, payload, *texts):
        """`texts` をすべて含む問題が、ちょうど 1 つあること。"""
        found = [p for p in payload["problems"] if all(t in p for t in texts)]
        self.assertEqual(len(found), 1, payload["problems"])


class FlowTest(_Case):
    def test_first_call_returns_task_identifiers_and_all_designs(self):
        self.task["required_documents"] = ["dl-glo001"]
        self.task["required_files"] = [self.write("src/a.py")]
        payload = self.first()
        self.assertEqual(payload["ids_to_resolve"], ["dl-desa00", "dl-glo001"])
        self.assertEqual(payload["documents_file"], str(self.documents))
        self.assertEqual(payload["paths"], ["src/a.py"])
        self.assertEqual(
            json.loads(self.documents.read_text(encoding="utf-8")),
            [DES, DES_BASIC, DES_G],
        )

    def test_second_call_returns_declared_and_linked_identifiers_and_keeps_files(self):
        payload = self.second()
        self.assertEqual(
            payload["ids_to_resolve"], ["dl-req001", "dl-req002", "dl-adr001"]
        )
        for path in self.passed:
            self.assertTrue(path.exists(), path)

    def test_third_call_returns_the_result_and_removes_the_files(self):
        payload = self.collect()
        self.assertEqual(len(self.resolved_files), 2)
        self.assertEqual(payload["problems"], [])
        self.assertEqual(payload["design_sections"], [placed("dl-desa00", DES, 3, 10)])
        for path in self.passed:
            self.assertFalse(path.exists(), path)

    def test_ends_at_the_second_call_when_nothing_is_declared_or_linked(self):
        self.sections[DES][1]["satisfies"] = []
        self.uses[DES] = []
        payload = self.second()
        self.assertEqual(payload["ids_to_resolve"], [])
        self.assertEqual(payload["requirement_sections"], [])
        self.assertEqual(payload["referenced_sections"], [])
        self.assertEqual(payload["paths"], [DES, DES_BASIC])
        for path in self.passed:
            self.assertFalse(path.exists(), path)


class ClassificationTest(_Case):
    def test_only_declared_requirements_are_to_be_satisfied(self):
        """リンクしただけの要件（dl-req002）は、参照する文書に入る。"""
        payload = self.collect()
        self.assertEqual(
            payload["requirement_sections"], [placed("dl-req001", REQ, 3, 6)]
        )
        self.assertEqual(
            ids(payload["referenced_sections"]), ["dl-req002", "dl-adr001"]
        )

    def test_linked_documents_are_not_read_in_full(self):
        """リンクしただけの別 feature の要件定義書は、全文を読む文書に入らない。"""
        self.items["dl-req002"] = location("dl-req002", REQ_G, 7, 9)
        payload = self.collect()
        self.assertEqual(
            payload["referenced_sections"][0], placed("dl-req002", REQ_G, 7, 9)
        )
        self.assertEqual(payload["paths"], [DES, REQ, DES_BASIC, REQ_BASIC])

    def test_requirement_both_declared_and_linked_appears_once(self):
        self.uses[DES].insert(0, (4, "dl-req001"))
        payload = self.collect()
        self.assertEqual(ids(payload["requirement_sections"]), ["dl-req001"])
        self.assertNotIn("dl-req001", ids(payload["referenced_sections"]))

    def test_links_to_the_task_own_sections_and_documents_are_left_out(self):
        self.task["design_section_ids"] = ["dl-desa00", "dl-desb00"]
        self.task["required_documents"] = ["dl-glo001"]
        self.uses[DES] = [(5, "dl-desb00"), (6, "dl-glo001")]
        payload = self.collect()
        self.assertEqual(payload["referenced_sections"], [])
        self.assertEqual(payload["paths"][0], GLOSSARY)

    def test_section_with_children_collects_from_the_children(self):
        self.task["design_section_ids"] = ["dl-chap00"]
        payload = self.collect()
        self.assertEqual(
            ids(payload["requirement_sections"]), ["dl-req001", "dl-req003"]
        )
        self.assertEqual(
            ids(payload["referenced_sections"]), ["dl-req002", "dl-adr001", "dl-oth001"]
        )

    def test_other_sections_are_not_collected(self):
        """範囲の終わりの行（10）は含み、次の節の最初の行（11）は含まない。"""
        self.task["design_section_ids"] = ["dl-desb00"]
        payload = self.collect()
        self.assertEqual(ids(payload["requirement_sections"]), ["dl-req003"])
        self.assertEqual(ids(payload["referenced_sections"]), ["dl-oth001"])

    def test_link_to_a_whole_document_has_no_heading(self):
        payload = self.collect()
        self.assertEqual(
            payload["referenced_sections"][1],
            {
                "id": "dl-adr001",
                "path": ADR,
                "heading": None,
                "start_line": 1,
                "end_line": 20,
            },
        )


class BasicDocumentTest(_Case):
    def test_feature_without_basic_documents_is_not_a_problem(self):
        (self.root / DES_BASIC).unlink()
        (self.root / REQ_BASIC).unlink()
        for state in (self.sections, self.uses, self.mentions):
            del state[DES_BASIC]
        payload = self.collect()
        self.assertEqual(payload["problems"], [])
        self.assertEqual(payload["paths"], [DES, REQ])

    def test_basic_documents_of_other_features_are_not_paired(self):
        self.write(DES_G, "---\nspec_type: design_basic\n---\n")
        self.write(REQ_G, "---\nspec_type: requirement_basic\n---\n")
        payload = self.collect()
        self.assertEqual(payload["paths"], [DES, REQ, DES_BASIC, REQ_BASIC])

    def test_spec_type_of_the_other_kind_is_reported(self):
        self.write(REQ, "---\nspec_type: design_detail\n---\n")
        self.assert_problem(self.collect(), REQ, "spec_type")


class ProblemTest(_Case):
    def test_unresolved_identifiers_are_reported_with_role_and_reason(self):
        self.task["required_documents"] = ["dl-glo001"]
        for identifier, role in (
            ("dl-desa00", "設計の節"),
            ("dl-glo001", "必読の文書"),
            ("dl-req001", "満たす要件の節"),
            ("dl-req002", "設計の節が参照する"),
        ):
            with self.subTest(identifier=identifier):
                self.resolved_files = []
                self.unresolved = {identifier: "どこにもありません"}
                self.assert_problem(
                    self.collect(), role, identifier, "どこにもありません"
                )

    def test_section_and_document_mixed_up(self):
        self.task["required_documents"] = ["dl-glo001"]
        for item, expected in (
            (location("dl-desa00", DES, kind="document"), "節ではなく文書"),
            (location("dl-glo001", GLOSSARY), "文書ではなく節"),
            (location("dl-req001", REQ, kind="document"), "節ではなく文書"),
        ):
            with self.subTest(identifier=item["dlid"]):
                self.resolved_files = []
                original = self.items[item["dlid"]]
                self.items[item["dlid"]] = item
                self.assert_problem(self.collect(), item["dlid"], expected)
                self.items[item["dlid"]] = original

    def test_design_section_outside_design_documents(self):
        self.items["dl-desa00"] = location("dl-desa00", REQ, 3, 10)
        payload = self.collect()
        self.assert_problem(payload, "dl-desa00", "設計書の節ではありません")
        self.assertEqual(payload["design_sections"], [])

    def test_declared_target_outside_requirement_documents(self):
        self.items["dl-req001"] = location("dl-req001", DES_G, 4, 8)
        payload = self.collect()
        self.assert_problem(payload, "dl-req001", "要件定義書の節ではありません")
        self.assertEqual(payload["requirement_sections"], [])
        self.assertNotIn(DES_G, payload["paths"])

    def test_direct_mention_anywhere_in_the_task_design(self):
        """タスクの設計の節の外（20 行目）の直書きでも、対応が宣言に移り終えていないので止める。"""
        self.mentions[DES] = [(20, "dl-req002")]
        self.assert_problem(
            self.collect(), DES, "20 行目", "dl-req002", "migrate-satisfies"
        )

    def test_declaration_error_in_the_task_design(self):
        self.errors = [self.declaration_error(DES)]
        self.assert_problem(self.collect(), f"{DES}:12", "書式が誤っています")

    def test_other_designs_do_not_stop_the_task(self):
        self.mentions[DES_G] = [(2, "dl-req002")]
        self.errors = [self.declaration_error(DES_G)]
        self.assertEqual(self.collect()["problems"], [])

    def test_missing_paths_are_listed(self):
        self.task["required_files"] = ["src/none.py"]
        payload = self.collect()
        self.assertEqual(payload["missing_paths"], ["src/none.py"])
        self.assert_problem(payload, "実在しない", "src/none.py")

    @staticmethod
    def declaration_error(path):
        return {
            "section_id": None,
            "path": path,
            "line": 12,
            "dlid": None,
            "message": "書式が誤っています",
        }


class StopTest(_Case):
    def assert_stops(self, result, *texts):
        code, payload = result
        self.assertEqual(code, 1, payload)
        self.assertEqual(payload["status"], "error")
        for text in texts:
            self.assertTrue(any(text in e for e in payload["errors"]), payload)

    def prepare(self):
        self.resolve(*self.first()["ids_to_resolve"])

    def assert_inputs_are_kept(self):
        for path in self.passed:
            self.assertTrue(path.exists(), path)

    def test_result_files_of_the_wrong_shape(self):
        satisfies = self.satisfies_result()
        del satisfies["errors"]
        sections = self.sections_result()
        del sections["documents"][0]["reference_uses"]
        for kwargs, text in (
            ({"satisfies": satisfies}, "errors"),
            ({"sections": sections}, "reference_uses"),
        ):
            with self.subTest(text=text):
                self.resolved_files = []
                self.prepare()
                self.assert_stops(self.later(**kwargs), text)
                self.assert_inputs_are_kept()

    def test_resolved_file_of_the_wrong_shape_or_unreadable(self):
        self.prepare()
        self.resolved_files[0].write_text('{"items": []}', encoding="utf-8")
        self.assert_stops(self.later(), "unresolved")
        self.assert_inputs_are_kept()
        self.resolved_files[0].unlink()
        self.assert_stops(self.later(), "resolved-0.json")

    def test_unreadable_documents_file(self):
        self.prepare()
        self.documents.unlink()
        self.assert_stops(self.later(), "documents.json")

    def test_design_missing_from_a_result(self):
        for name in ("satisfies", "sections"):
            with self.subTest(name=name):
                self.resolved_files = []
                self.prepare()
                result = getattr(self, f"{name}_result")()
                result["documents"] = result["documents"][:-1]
                self.assert_stops(self.later(**{name: result}), DES_G)
                self.assert_inputs_are_kept()

    def test_bad_plan_or_task(self):
        for plan in (
            {"tasks": []},
            {"tasks": None},
            {"tasks": [{"task_id": "TASK-001"}]},
        ):
            with self.subTest(plan=plan):
                self.plan = plan
                self.assert_stops(self.run_cli())
                self.assertFalse(self.documents.exists())

    def test_missing_doc_structure(self):
        (self.root / ".doc_structure.yaml").unlink()
        self.assert_stops(self.run_cli())

    def test_partial_arguments_are_rejected(self):
        for argv in (["--satisfies", "a", "--sections", "b"], ["--resolved-file", "c"]):
            with self.subTest(argv=argv), redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as caught:
                    self.run_cli(*argv)
                self.assertEqual(caught.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
