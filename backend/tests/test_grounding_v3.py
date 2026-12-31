import unittest
from unittest.mock import patch
from realtime import grounding, qwen_candidate
from tools import qwen_trial


class Grounding(unittest.TestCase):
    def test_exact(self):
        self.assertEqual(grounding.arithmetic("Calculate -(9+4)/6."), "-13/6")
        for expr in ("2**100", "1/0", "13//4", "f(2)", "1+2 dollars"):
            self.assertIsNone(grounding.arithmetic(expr))

    def test_selection(self):
        self.assertIn("COUNT(*)", grounding.guidance("SQL count null rows", False))
        self.assertNotIn("COUNT(*)", grounding.guidance("count letters", False))

    @patch.dict("os.environ", KIYRA_V3="1")
    def test_packet(self):
        rows = qwen_trial.bank()
        self.assertEqual(len(rows), 24)
        for q, checks in rows:
            system, user, _, temp, limit = qwen_candidate.request(q, False)
            self.assertEqual((user,temp,limit), (q,0.2,512))
            self.assertTrue(all(checks))
        self.assertIn("= 11", qwen_candidate.request("5+6",False)[0])

    @patch.dict("os.environ", KIYRA_V3="0")
    def test_original(self):
        self.assertTrue(qwen_candidate.request("5+6", False)[0].startswith("Answer the exact"))

    @patch.dict("os.environ", KIYRA_V3="1")
    def test_score(self):
        import tempfile
        from pathlib import Path
        from contextlib import redirect_stdout
        from io import StringIO
        t = qwen_trial
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            key, results = {}, {}
            for n in range(1, 25):
                for c, arm in zip("AB", ("plain", "kiyra")):
                    key[f"{n:03}{c}"] = arm
                    results[f"{n}:{arm}"] = dict(answer="ok", streamed="ok", first=.5,
                        total=1, warnings=[], finish="length" if n == 1 else "stop")
            votes = list(t.packet(t.bank(), results, key))
            for v in votes:
                v.update(met=[True]*len(v["checks"]), accurate=True, complete=True,
                         no_invented_claims=True)
            for name, value in (("results",results),("key",key),("review",votes)):
                t.b.write(root/(name+".json"), value)
            with redirect_stdout(StringIO()) as output:
                t.score(root, root/"review.json")
            self.assertEqual(output.getvalue().count("23 / 24 correct"), 2)
