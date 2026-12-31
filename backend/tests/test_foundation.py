import io
import os
import unittest
from unittest.mock import patch

from realtime import answer_path as a
from tools import foundation as f, model_pair as pair


class Foundation(unittest.TestCase):
    def test_quotes(self):
        for q in ["What's 'node. js'?", 'print("node. js")', 'Use `node. js`']:
            self.assertEqual(a.preserve(q, q.replace("node. js", "node.js")), q)

    def test_operators_and_names(self):
        q = "Is req.body === user.id?"
        for edited in ["Is req.query === user.id?", q.replace("===", "==")]:
            self.assertEqual(a.preserve(q, edited), q)
        self.assertEqual(a.preserve("Great. " + q, q), q)

    def test_trace_scoped(self):
        trace = {}
        token = a.audit.set(trace)
        try:
            with patch.dict(os.environ, KIYRA_V6="0", KIYRA_V5="1"):
                info = a.describe(f.Probe(), "secret req.id", "a", "b", "c", "d",
                                  direct=False, compact=True)
            self.assertEqual(info["profile"], "v5")
            self.assertEqual(info["missing_literals"], 1)
            self.assertNotIn("secret", str(info))
            self.assertEqual(trace["final_input"], "d")
        finally:
            a.audit.reset(token)
        self.assertIsNone(a.audit.get())

    def test_bypass(self):
        info = a.describe(None, "x", "x", "x", "x", "", direct=True, compact=True, exact=True)
        self.assertEqual(info["route"], "computed")
        self.assertNotIn("missing_literals", info)

    def test_bank(self):
        with patch.dict(os.environ, KIYRA_V5="1", KIYRA_V6="0"):
            f.quick()

    def test_coder(self):
        coder = "qwen2.5-coder:7b"
        with patch.object(pair, "MODELS", ("qwen3.5:4b", coder)):
            self.assertEqual([q for q, _ in pair.bank()], f.questions()[:90])
        response = io.BytesIO(b'{"done":true,"message":{"content":"ok"},"done_reason":"stop"}\n')
        with patch.object(pair, "post", return_value=response) as post:
            pair.generate(coder, "hi")
            self.assertNotIn("think", post.call_args.args[1])
