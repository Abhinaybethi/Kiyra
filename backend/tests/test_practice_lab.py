import contextlib
import io
import re
import unittest
from unittest.mock import Mock

from practice.checker import check
from practice.drills import quizzes, problems
from practice.__main__ import drill


class PracticeTests(unittest.TestCase):
    def test_generated_values(self):
        for q in quizzes(92, 100):
            self.assertEqual(len(set(q.options)), 4)
            self.assertEqual(q.options["ABCD".index(q.letter)], q.answer)
            nums = list(map(int, re.findall(r"\d+", q.question)))
            if q.topic == "Percentage":
                expected = nums[1] * nums[0] / 100
            elif q.topic == "Speed":
                expected = nums[0] / nums[1]
            elif q.topic == "Average":
                expected = sum(nums) / 3
            elif q.topic == "Series":
                expected = 3*nums[3] - 3*nums[2] + nums[1]
            elif q.topic == "Ratio":
                expected = nums[2] - nums[2]*nums[1]/sum(nums[:2])
            else:
                expected = nums[0]*(100+nums[1])/100
            self.assertEqual(q.answer, expected)

    def test_oracles(self):
        for seed in range(10):
            for task in problems(seed):
                self.assertTrue(check(task.solution, task.cases)[0], task.title)
                self.assertFalse(check("def solve(x): return 0", task.cases)[0])

    def test_fenced(self):
        self.assertTrue(check("```python\ndef solve(x): return x[::-1]\n```", [("ab", "ba")])[0])

    def test_limits(self):
        for body in ("import sys", "return open('file')", "while True: pass",
                     "return x.__class__", "return range(1000)", "return 1",
                     "for a in range(200):\n        for b in range(200):\n            a += 1"):
            self.assertFalse(check("def solve(x):\n    " + body, [(1, True)])[0])

    def test_scoring(self):
        quiz = list(quizzes(1, 1))
        responses = [quiz[0].letter, "A or B"]
        for task in problems(1):
            responses.extend(["def solve(x): return 0", task.solution])
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            score = drill("all", 1, 2, Mock(side_effect=responses))
        self.assertEqual(score["Aptitude"], (1, 2))
        self.assertEqual(score["Coding first attempt"], (0, 6))
        self.assertIn("passed on retry: 6", output.getvalue())


class GradingTests(unittest.TestCase):
    def test_option_extraction(self):
        from practice.grading import parse_choice
        for reply in ["C", "C) 50", "50", "Calculation 500 × 0.1 = 50\n**Answer: C) 50**",
                      "The correct option is C.", "Final answer: 50", r"\boxed{C}"]:
            self.assertEqual(parse_choice(reply, [55, 40, 50, 45]), "C", reply)
        for reply in ["A or C", "B) 50", "Answer: A\nAnswer: C", "500 × 0.1 = 50", ""]:
            self.assertIsNone(parse_choice(reply, [55, 40, 50, 45]), reply)
        self.assertEqual(parse_choice("B) 10", [9, 10, 11, 8]), "B")

    def test_new_syntax(self):
        tasks = list(problems(42))
        for i, body in [
            (0, "a = list(x)\n    a.reverse()\n    return ''.join(a)"),
            (2, "a = []\n    for v in x:\n        if v not in a:\n            a.append(v)\n    return len(a)"),
            (2, "a = set()\n    for v in x:\n        a.add(v)\n    return len(a)"),
            (3, "return sum([v for v in x if v % 2 == 0])"),
            (3, "a = [0]\n    for v in x:\n        if v % 2 == 0:\n            a.append(v)\n    return sum(a)"),
            (5, "a = list(set(x))\n    a.sort()\n    return a"),
        ]:
            ok, detail = check("def solve(x):\n    " + body, tasks[i].cases)
            self.assertTrue(ok, detail)

    def test_no_input_mutation(self):
        cases = [([2, 1], [1, 2])]
        self.assertTrue(check("def solve(x):\n    x.sort()\n    return x", cases)[0])
        self.assertEqual(cases[0][0], [2, 1])
        self.assertFalse(check("def solve(x):\n    x.append(x)\n    return x", cases)[0])
