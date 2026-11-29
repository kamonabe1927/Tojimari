"""テストファイルの終わり方を確かめる。ファイルを読むだけで、何も実行しない。"""

import ast
import glob
import os
import unittest

GUARD = 'if __name__ == "__main__":\n    unittest.main()\n'
_EXPECTED = ast.dump(ast.parse(GUARD).body[0])


def guard_problems(source):
    """テストファイルの中身（文字列）を受け取り、決まりに合わない点を文字列の一覧で返す。合っていれば空。"""
    body = ast.parse(source).body
    problems = []
    if not body or ast.dump(body[-1]) != _EXPECTED:
        problems.append("最後の文が __main__ のガードではない")
    for stmt in body[:-1]:
        for node in ast.walk(stmt):
            if isinstance(node, ast.Name) and node.id == "__name__":
                problems.append("%d 行目: 最後より前に __name__ がある" % node.lineno)
    return problems


def test_files():
    """tests/ の test_*.py のパスを、名前の順で返す。"""
    here = os.path.dirname(os.path.abspath(__file__))
    return sorted(glob.glob(os.path.join(here, "test_*.py")))


class GuardProblemsTest(unittest.TestCase):
    def test_guard_at_end(self):
        src = (
            "import unittest\n\n\n"
            "class T(unittest.TestCase):\n"
            "    def test_a(self):\n"
            "        self.assertEqual(type(self).__name__, 'T')\n\n\n"
            + GUARD
        )
        self.assertEqual([], guard_problems(src))

    def test_guard_in_middle(self):
        src = (
            "import unittest\n\n\n"
            + GUARD
            + "\n\nclass T(unittest.TestCase):\n    pass\n"
        )
        problems = guard_problems(src)
        self.assertTrue(any("最後の文が" in p for p in problems), problems)
        self.assertTrue(any("行目" in p for p in problems), problems)

    def test_no_guard(self):
        for src in ("import unittest\n\n\nclass T(unittest.TestCase):\n    pass\n", ""):
            with self.subTest(src=src):
                problems = guard_problems(src)
                self.assertTrue(any("最後の文が" in p for p in problems), problems)

    def test_other_form(self):
        two = "import unittest\n\n\n" + GUARD + "\n\n" + GUARD
        self.assertTrue(any("行目" in p for p in guard_problems(two)))
        other = (
            "import unittest\n\n\n"
            'if __name__ == "__main__":\n    unittest.main(verbosity=2)\n'
        )
        self.assertTrue(any("最後の文が" in p for p in guard_problems(other)))


class TestFilesTest(unittest.TestCase):
    def test_every_test_file_ends_with_guard(self):
        paths = test_files()
        names = [os.path.basename(p) for p in paths]
        self.assertGreaterEqual(len(paths), 13, names)
        self.assertIn("test_guard.py", names)
        self.assertIn("test_check.py", names)
        for path in paths:
            name = os.path.basename(path)
            with self.subTest(file=name):
                with open(path, encoding="utf-8") as f:
                    problems = guard_problems(f.read())
                self.assertEqual([], problems, "%s: %s" % (name, problems))


if __name__ == "__main__":
    unittest.main()
