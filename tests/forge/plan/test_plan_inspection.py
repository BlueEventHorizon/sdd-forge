#!/usr/bin/env python3
"""plan_inspection.py（計画書検査 CH-01）の単体テスト。

5 種の違反（自己依存・存在しないタスクへの依存・依存の循環・設計 ID の不一致・
必読文書の型の誤り）がそれぞれ検出されること、違反が無ければ空の一覧を返すこと、
入力を変更しないことを検証する。
"""

import copy
import importlib.util
import unittest
from pathlib import Path
from tests import REPO_ROOT


_MODULE_PATH = (
    REPO_ROOT / "plugins" / "forge" / "scripts" / "plan" / "plan_inspection.py"
)
_SPEC = importlib.util.spec_from_file_location("plan_inspection", _MODULE_PATH)
plan_inspection = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(plan_inspection)


def make_task(
    task_id,
    depends_on=None,
    design_section_ids=None,
    required_documents=None,
    required_files=None,
):
    return {
        "task_id": task_id,
        "title": task_id,
        "priority": 50,
        "status": "pending",
        "design_section_ids": (
            design_section_ids if design_section_ids is not None else ["dl-sec001"]
        ),
        "depends_on": depends_on or [],
        "group_id": None,
        "build_check": "per_task",
        "description": ["x"],
        "acceptance_criteria": None,
        "required_documents": required_documents
        if required_documents is not None
        else [],
        "required_files": required_files if required_files is not None else [],
    }


def make_plan(tasks):
    return {"tasks": tasks}


class FindDependencyViolationsTest(unittest.TestCase):
    def test_no_violation_returns_empty_list(self):
        deps = {"A": [], "B": ["A"], "C": ["A", "B"]}
        self.assertEqual(plan_inspection.find_dependency_violations(deps), [])

    def test_self_dependency(self):
        result = plan_inspection.find_dependency_violations({"A": ["A"]})
        self.assertEqual(len(result), 1)
        self.assertIn("A", result[0])
        self.assertIn("自分自身", result[0])

    def test_unknown_dependency(self):
        result = plan_inspection.find_dependency_violations({"A": ["X"]})
        self.assertEqual(len(result), 1)
        self.assertIn("存在しない", result[0])
        self.assertIn("X", result[0])

    def test_cycle_of_two(self):
        result = plan_inspection.find_dependency_violations({"A": ["B"], "B": ["A"]})
        self.assertEqual(len(result), 1)
        self.assertIn("循環", result[0])
        self.assertIn("A", result[0])
        self.assertIn("B", result[0])

    def test_cycle_of_three_with_tail(self):
        deps = {"A": ["B"], "B": ["C"], "C": ["A"], "D": ["A"]}
        result = plan_inspection.find_dependency_violations(deps)
        self.assertEqual(len(result), 1)
        self.assertIn("循環", result[0])

    def test_self_dependency_is_not_reported_as_cycle(self):
        result = plan_inspection.find_dependency_violations({"A": ["A"]})
        self.assertFalse(any("循環" in message for message in result))

    def test_diamond_is_not_a_cycle(self):
        deps = {"A": [], "B": ["A"], "C": ["A"], "D": ["B", "C"]}
        self.assertEqual(plan_inspection.find_dependency_violations(deps), [])

    def test_long_chain_does_not_hit_recursion_limit(self):
        deps = {"T0": []}
        for i in range(1, 5000):
            deps[f"T{i}"] = [f"T{i - 1}"]
        self.assertEqual(plan_inspection.find_dependency_violations(deps), [])

    def test_does_not_mutate_input(self):
        deps = {"A": ["B", "A"], "B": ["A", "X"]}
        before = copy.deepcopy(deps)
        plan_inspection.find_dependency_violations(deps)
        self.assertEqual(deps, before)


class InspectPlanTest(unittest.TestCase):
    def test_valid_plan_returns_empty_list(self):
        plan = make_plan(
            [
                make_task("TASK-001", required_documents=["DLID-doc001"]),
                make_task("TASK-002", depends_on=["TASK-001"], required_files=["a.py"]),
                make_task("TASK-003", design_section_ids=["dl-sec001", "dl-sec002"]),
            ]
        )
        self.assertEqual(plan_inspection.inspect_plan(plan), [])

    def test_self_dependency(self):
        plan = make_plan([make_task("TASK-001", depends_on=["TASK-001"])])
        result = plan_inspection.inspect_plan(plan)
        self.assertEqual(len(result), 1)
        self.assertIn("自分自身", result[0])

    def test_unknown_dependency(self):
        plan = make_plan([make_task("TASK-001", depends_on=["TASK-999"])])
        result = plan_inspection.inspect_plan(plan)
        self.assertEqual(len(result), 1)
        self.assertIn("TASK-999", result[0])

    def test_cycle(self):
        plan = make_plan(
            [
                make_task("TASK-001", depends_on=["TASK-002"]),
                make_task("TASK-002", depends_on=["TASK-001"]),
            ]
        )
        result = plan_inspection.inspect_plan(plan)
        self.assertEqual(len(result), 1)
        self.assertIn("循環", result[0])

    def test_dependency_on_task_with_invalid_depends_on_is_not_reported_as_unknown(
        self,
    ):
        plan = make_plan(
            [
                make_task("TASK-001", depends_on=["TASK-002"]),
                make_task("TASK-002", depends_on="TASK-003"),
            ]
        )
        result = plan_inspection.inspect_plan(plan)
        self.assertEqual(len(result), 1)
        self.assertIn("TASK-002 の depends_on", result[0])

    def test_non_string_task_id_is_reported_as_task_id(self):
        plan = make_plan([make_task(123, depends_on=[])])
        result = plan_inspection.inspect_plan(plan)
        self.assertEqual(len(result), 1)
        self.assertIn("task_id は文字列", result[0])

    def test_task_without_design_section_ids(self):
        """実現する設計の節を持たないタスクは、設計漏れ・計画漏れを数えられない。"""
        for bad in ([], None, "dl-sec001", [1]):
            with self.subTest(value=bad):
                plan = make_plan([make_task("TASK-001")])
                plan["tasks"][0]["design_section_ids"] = bad
                result = plan_inspection.inspect_plan(plan)
                self.assertEqual(len(result), 1)
                self.assertIn("TASK-001", result[0])
                self.assertIn("design_section_ids", result[0])

    def test_required_fields_not_list(self):
        for field in ("required_documents", "required_files"):
            for bad in ("docs/a.md", {"design_docs": ["docs/a.md"]}, ["docs/a.md", 1]):
                with self.subTest(field=field, value=bad):
                    plan = make_plan([make_task("TASK-001")])
                    plan["tasks"][0][field] = bad
                    result = plan_inspection.inspect_plan(plan)
                    self.assertEqual(len(result), 1)
                    self.assertIn(field, result[0])

    def test_multiple_violations_are_all_reported(self):
        plan = make_plan(
            [
                make_task("TASK-001", depends_on=["TASK-001"], design_section_ids=[]),
                make_task("TASK-002", depends_on=["TASK-404"]),
            ]
        )
        self.assertEqual(len(plan_inspection.inspect_plan(plan)), 3)

    def test_cycle_through_a_group_is_reported(self):
        """グループの途中のメンバーが、そのグループを待つ外のタスクを待つと、どちらも始められない。"""
        tasks = [
            make_task("TASK-001"),
            make_task("TASK-002", depends_on=["TASK-001"]),
            make_task("TASK-003", depends_on=["TASK-002"]),
        ]
        tasks[0]["group_id"] = "GROUP-001 (1/2)"
        tasks[2]["group_id"] = "GROUP-001 (2/2)"
        result = plan_inspection.inspect_plan(make_plan(tasks))
        self.assertEqual(len(result), 1)
        for word in ("循環", "GROUP-001", "TASK-002"):
            self.assertIn(word, result[0])

    def test_one_way_dependency_between_groups_is_accepted(self):
        tasks = [
            make_task("TASK-001"),
            make_task("TASK-002", depends_on=["TASK-001"]),
            make_task("TASK-003", depends_on=["TASK-001", "TASK-002"]),
            make_task("TASK-004", depends_on=["TASK-003"]),
        ]
        for index, task in enumerate(tasks):
            task["group_id"] = f"GROUP-00{index // 2 + 1} ({index % 2 + 1}/2)"
        self.assertEqual(plan_inspection.inspect_plan(make_plan(tasks)), [])

    def test_on_group_complete_on_non_final_member_is_reported(self):
        """ビルドの確認はグループの最後のタスクに置く。途中のメンバーへの指定は拒否する。"""
        tasks = [
            make_task("TASK-001"),
            make_task("TASK-002", depends_on=["TASK-001"]),
            make_task("TASK-003", depends_on=["TASK-002"]),
        ]
        for index, task in enumerate(tasks):
            task["group_id"] = f"GROUP-001 ({index + 1}/3)"
        tasks[0]["build_check"] = "on_group_complete"
        result = plan_inspection.inspect_plan(make_plan(tasks))
        self.assertEqual(len(result), 1)
        self.assertIn("TASK-001", result[0])
        self.assertIn("GROUP-001", result[0])
        self.assertIn("on_group_complete", result[0])

    def test_on_group_complete_on_final_member_is_accepted(self):
        tasks = [make_task("TASK-001"), make_task("TASK-002", depends_on=["TASK-001"])]
        tasks[0]["group_id"] = "GROUP-001 (1/2)"
        tasks[0]["build_check"] = "skip"
        tasks[1]["group_id"] = "GROUP-001 (2/2)"
        tasks[1]["build_check"] = "on_group_complete"
        self.assertEqual(plan_inspection.inspect_plan(make_plan(tasks)), [])

    def test_on_group_complete_without_group_is_not_reported_here(self):
        """グループに属さないタスクは、この検査の対象外である。"""
        task = make_task("TASK-001")
        task["build_check"] = "on_group_complete"
        self.assertEqual(plan_inspection.inspect_plan(make_plan([task])), [])

    def test_does_not_mutate_input(self):
        plan = make_plan(
            [
                make_task(
                    "TASK-001",
                    depends_on=["TASK-002", "TASK-001"],
                    design_section_ids=[],
                ),
                make_task("TASK-002", depends_on=["TASK-001"]),
            ]
        )
        plan["tasks"][1]["required_files"] = "bad"
        before = copy.deepcopy(plan)
        plan_inspection.inspect_plan(plan)
        self.assertEqual(plan, before)

    def test_non_dict_plan_and_non_list_tasks(self):
        self.assertEqual(len(plan_inspection.inspect_plan([])), 1)
        self.assertEqual(len(plan_inspection.inspect_plan({"tasks": {}})), 1)


if __name__ == "__main__":
    unittest.main()
