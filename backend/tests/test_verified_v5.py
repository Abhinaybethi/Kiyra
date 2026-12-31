import contextlib
import io
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from realtime.verified import solve
from realtime.qwen_candidate import exact
from tools import qwen_trial as t


class VerifiedTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Node required for independent JS comparison")
    def test_node(self):
        # Fixed trusted oracle. Only JSON numbers cross the process boundary.
        rng = random.Random(671)
        cases = [[[rng.randrange(-50, 50) for _ in range(i % 20)], rng.randrange(-20,20),
                  rng.randrange(-8,8)] for i in range(50)]
        js = """const rows=JSON.parse(require('fs').readFileSync(0,'utf8'))
        console.log(JSON.stringify(rows.map(([xs,k,m]) => xs.filter(v=>v>k).map(v=>v*m))))"""
        expected = json.loads(subprocess.check_output(
            ["node", "-e", js], input=json.dumps(cases), text=True, timeout=10))
        for (xs,k,m), result in zip(cases,expected):
            answer = solve(f"{xs}.filter(v => v > {k}).map(v => v * {m})")
            self.assertEqual(json.loads(answer.split("→ ")[-1]), result)

    def test_sql(self):
        for i in range(50):
            values = [i, None, i, -i, i+1]
            text = ", ".join("NULL" if x is None else str(x) for x in values)
            ans = solve(f"SQL rows: [{text}]. Find COUNT(DISTINCT v), COUNT(*) and SUM(v).")
            nums = [x for x in values if x is not None]
            self.assertEqual([int(line.split(" = ")[1]) for line in ans.splitlines()[:3]],
                             [len(set(nums)), len(values), sum(nums)])
        self.assertIn("AVG(x) = NULL", solve("SQL rows: [NULL]. Find AVG(x)."))

    def test_promise(self):
        for body, result in [("{ a + 3 }", "undefined"), ("{ return a + 3; }", "8"), ("a + 3", "8")]:
            question = f"Promise.resolve(5).then(a => {body}).then(console.log)"
            self.assertTrue(solve(question).startswith("It logs " + result + "."))

    def test_reject(self):
        for q in ("[1].map(x=>process.exit())", "[1].map(x=>x+2);alert(1)",
                  "[1].map(x=>y+1)", "[1].map(x=>x--2)", "[1.2].filter(x=>x>0)",
                  "[999999999].map(x=>x*999999999)", "SQL rows: [1]. Find COUNT(x); DROP TABLE sample",
                  "SQL rows: [1]. Find SUM(x) and AVG(y)", "SQL rows: [1]. Find AVG(*)",
                  "SQL rows: [1]. Find COUNT(*) and explain transactions"):
            self.assertIsNone(solve(q), q)

    @patch.dict(os.environ, KIYRA_V4="1", KIYRA_V5="1")
    def test_pair(self):
        rows = t.bank()
        self.assertEqual(len(rows), 24)
        self.assertEqual(sum(solve(q) is not None for q,_ in rows), 8)
        self.assertEqual(t.arms(), ("v4","v5"))
        with patch.dict(os.environ, KIYRA_V5="0"):
            self.assertIsNone(exact(rows[0][0]))
            self.assertEqual(exact("2+2"), "4")
        key, results = {}, {}
        for n in range(1,25):
            for label,arm in zip("AB",t.arms()):
                key[f"{n:03}{label}"] = arm
                results[f"{n}:{arm}"] = dict(first=.1,total=.5,answer="ok",streamed="ok",
                                             finish="stop",warnings=[])
        votes = list(t.packet(rows,results,key))
        for item in votes:
            item.update(accurate=True,complete=True,no_invented_claims=True,
                        met=[True]*len(item["checks"]))
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name,value in (("results",results),("key",key),("review",votes)):
                t.b.write(root/(name+".json"),value)
            with contextlib.redirect_stdout(io.StringIO()) as output:
                t.score(root,root/"review.json")
            self.assertIn("JS/SQL supported 8 questions", output.getvalue())
            self.assertIn("other 14 questions", output.getvalue())


def test_v5_session(monkeypatch):
    import asyncio
    from test_interview_listening_mode import FakeProvider

    class NoGeneration(FakeProvider):
        model_name = t.MODEL
        provider_label = "ollama"

        async def complete(self, *args, **kwargs):
            raise AssertionError("A verified answer reached the model")

    monkeypatch.setenv("KIYRA_V5", "1")
    monkeypatch.setenv("KIYRA_V4", "1")
    for question, _ in t.bank():
        expected = solve(question)
        if expected:
            row = asyncio.run(t.b.generate(NoGeneration(), question, True))
            assert row["streamed"] == row["answer"] == expected
