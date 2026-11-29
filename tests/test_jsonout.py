import copy
import json
import unittest

from tests.recorded import FakeSystem
from tojimari import check
from tojimari.jsonout import render_json


def plain(report) -> str:
    return json.dumps(report, ensure_ascii=False, indent=2) + "\n"


def raw_chars(text):
    return [c for c in text if 0x7F <= ord(c) <= 0x9F]


class RenderJsonTest(unittest.TestCase):
    def test_del_c1_in_value(self):
        data = {"a": "x\x7f\x80\x9b\x9fy"}
        out = render_json(data)
        self.assertEqual(out, '{\n  "a": "x\\u007f\\u0080\\u009b\\u009fy"\n}\n')
        self.assertEqual(raw_chars(out), [])
        self.assertEqual(json.loads(out), data)

    def test_all_33_chars(self):
        for code in range(0x7F, 0xA0):
            with self.subTest(code=code):
                data = {"v": chr(code)}
                out = render_json(data)
                self.assertIn("\\u%04x" % code, out)
                self.assertEqual(raw_chars(out), [])
                self.assertEqual(json.loads(out), data)

    def test_boundary(self):
        data = {"v": "\x7e\xa0"}
        out = render_json(data)
        self.assertIn("\x7e\xa0", out)
        self.assertEqual(out, plain(data))

    def test_other_chars_unchanged(self):
        data = {"v": "外から届く入口\u00e9\u202e\u2028\u2029"}
        out = render_json(data)
        for ch in "外から届く入口\u00e9\u202e\u2028\u2029":
            self.assertIn(ch, out)
        self.assertNotIn("\\u", out)
        self.assertEqual(out, plain(data))

    def test_c0_keeps_current_form(self):
        data = {"v": "\x1b\n\t\x00"}
        out = render_json(data)
        self.assertIn("\\u001b\\n\\t\\u0000", out)
        self.assertEqual(out, plain(data))

    def test_c0_and_del_c1_mixed(self):
        data = {"v": "a\x1b\x7f\x9bあ"}
        out = render_json(data)
        self.assertIn('"a\\u001b\\u007f\\u009bあ"', out)
        self.assertEqual(json.loads(out), data)

    def test_key(self):
        data = {"k\x7f\x9b": 1}
        out = render_json(data)
        self.assertIn('"k\\u007f\\u009b": 1', out)
        self.assertEqual(raw_chars(out), [])
        self.assertEqual(json.loads(out), data)

    def test_literal_backslash_u007f_sequence(self):
        data = {"v": "\\u007f"}
        out = render_json(data)
        self.assertIn('"\\\\u007f"', out)
        self.assertEqual(out, plain(data))
        loaded = json.loads(out)
        self.assertEqual(loaded["v"], "\\u007f")
        self.assertEqual(len(loaded["v"]), 6)

    def test_backslash_then_del(self):
        data = {"v": "\\\x7f"}
        out = render_json(data)
        self.assertIn('"\\\\\\u007f"', out)
        self.assertEqual(json.loads(out), data)

    def test_quote_then_del(self):
        data = {"v": "\"\x7f"}
        out = render_json(data)
        self.assertEqual(json.loads(out), data)
        self.assertEqual(raw_chars(out), [])

    def test_nested_and_indent(self):
        data = {"a": [{"b": "\x9b"}], "c": None, "d": True, "e": 1}
        out = render_json(data)
        self.assertEqual(json.loads(out), data)
        want_lines = json.dumps(data, ensure_ascii=False, indent=2).split("\n")
        self.assertEqual(len(out.split("\n")), len(want_lines) + 1)
        self.assertTrue(out.endswith("}\n"))
        self.assertFalse(out.endswith("\n\n"))

    def test_recorded_output_unchanged(self):
        report = check.collect(FakeSystem())
        self.assertEqual(render_json(report), plain(report))

    def test_input_not_modified(self):
        data = {"a": "x\x7f\x9b", "b": ["\x80"]}
        before = copy.deepcopy(data)
        render_json(data)
        self.assertEqual(data, before)


if __name__ == "__main__":
    unittest.main()
