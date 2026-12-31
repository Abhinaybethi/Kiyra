import unittest
from unittest.mock import patch
from realtime import qwen_candidate as v
from tools import qwen_trial as t


@patch.dict("os.environ", KIYRA_V4="1", KIYRA_V3="0")
class DirectTests(unittest.TestCase):
    def test_regressions(self):
        self.assertEqual(v.exact("Calculate (83 - 17) * 4 / 3."), "88")
        self.assertEqual(v.exact("What is 45 / (3 + 2) - 14?"), "-5")
        self.assertEqual(v.exact("0*4"), "0")

    def test_metrics(self):
        self.assertEqual(v.exact("For 12 true positives, 4 false positives, and 3 false negatives, compute precision and recall."),
                         "Precision = 12/16 (75.00%)\nRecall = 12/15 (80.00%)")
        self.assertIn("undefined", v.exact("Calculate precision and recall for 0 true positives, 1 false positive and 0 false negatives"))

    def test_decline(self):
        for q in ("1/0", "2**3", "3+5 and explain", "1+2;print(9)",
                  "Given 1 true positive, 2 true positives and 3 false negatives, compute precision and recall"):
            self.assertIsNone(v.exact(q))

    def test_trial(self):
        rows = t.bank()
        self.assertEqual(len(rows), 24)
        self.assertEqual(sum(v.exact(q) is not None for q,_ in rows), 3)
        self.assertEqual(v.request("Explain arrays", False),
                         ("Answer this interview question accurately and completely. Be concise.",
                          "Explain arrays", True, 0.2, 512))

    def test_off(self):
        with patch.dict("os.environ", KIYRA_V4="0"):
            self.assertIsNone(v.exact("1+2"))


def test_direct_session(monkeypatch):
    import asyncio
    from test_interview_listening_mode import FakeProvider

    class NoGeneration(FakeProvider):
        model_name = t.MODEL
        provider_label = "ollama"
        last_done_reason = "length"

        async def complete(self, *args, **kwargs):
            raise AssertionError("Numeric result sent to model")

    monkeypatch.setenv("KIYRA_V4", "1")
    for q, expected in [("Calculate (83 - 17) * 4 / 3.", "88"),
                        ("What is 45 / (3 + 2) - 14?", "-5")]:
        row = asyncio.run(t.b.generate(NoGeneration(), q, True))
        assert row["streamed"] == row["answer"] == expected
        assert row["finish"] == "stop"
