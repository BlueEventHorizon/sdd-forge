"""review_common.py（review と start-implement の script が共通で使う部品）の単体テスト。

部品の使い手（resident_reviewer.py など）がその部品に期待する振る舞いを、ここで 1 回だけ確かめる。
"""

import importlib.util
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock


from tests import REPO_ROOT

MODULE = REPO_ROOT / "plugins" / "forge" / "scripts" / "review" / "review_common.py"

_spec = importlib.util.spec_from_file_location("review_common", MODULE)
common = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(common)


class EmitTest(unittest.TestCase):
    def _emit(self, payload):
        out = io.StringIO()
        with redirect_stdout(out):
            common.emit(payload)
        return out.getvalue()

    def test_writes_one_json_object_on_one_line(self):
        text = self._emit({"b": 1, "a": 2})
        self.assertEqual(text.count("\n"), 1)
        self.assertTrue(text.endswith("\n"))
        self.assertEqual(json.loads(text), {"a": 2, "b": 1})

    def test_keeps_non_ascii_as_is(self):
        text = self._emit({"理由": "日本語"})
        self.assertIn("日本語", text)
        self.assertNotIn("\\u", text)

    def test_keys_are_sorted(self):
        text = self._emit({"b": 1, "a": 2})
        self.assertLess(text.index('"a"'), text.index('"b"'))


class ErrorTest(unittest.TestCase):
    def test_returns_exit_code_1_and_prints_errors_array(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = common.error("理由 1", "理由 2")
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(out.getvalue()), {"errors": ["理由 1", "理由 2"]})


class PublishJsonTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)

    def test_publishes_utf8_json_and_leaves_no_temporary_file(self):
        target = self.dir / "out.json"
        common.publish_json(target, {"本文": "日本語\n改行"})
        self.assertEqual(
            json.loads(target.read_bytes().decode("utf-8")), {"本文": "日本語\n改行"}
        )
        self.assertEqual([p.name for p in self.dir.iterdir()], ["out.json"])

    def test_target_name_does_not_exist_until_the_single_replace(self):
        target = self.dir / "out.json"
        real_replace = os.replace
        seen = {}

        def spy(src, dst):
            seen["target_existed"] = Path(dst).exists()
            seen["draft_is_complete_json"] = json.loads(
                Path(src).read_text(encoding="utf-8")
            ) == {"k": "v"}
            seen["same_directory"] = Path(src).parent == Path(dst).parent
            real_replace(src, dst)

        with mock.patch.object(os, "replace", side_effect=spy):
            common.publish_json(target, {"k": "v"})
        self.assertEqual(
            seen,
            {
                "target_existed": False,
                "draft_is_complete_json": True,
                "same_directory": True,
            },
        )

    def test_failure_removes_the_temporary_file_and_does_not_create_the_target(self):
        target = self.dir / "out.json"
        with mock.patch.object(os, "replace", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                common.publish_json(target, {"k": "v"})
        self.assertEqual(list(self.dir.iterdir()), [])

    def test_unserializable_payload_removes_the_temporary_file(self):
        target = self.dir / "out.json"
        with self.assertRaises(TypeError):
            common.publish_json(target, {"k": object()})
        self.assertEqual(list(self.dir.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
