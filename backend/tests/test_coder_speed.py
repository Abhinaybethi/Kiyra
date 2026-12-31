import io
import json
from unittest import TestCase
from unittest.mock import patch
from tools import coder_speed as speed
from realtime import core


class SpeedTests(TestCase):
    def test_matched_requests(self):
        for case in speed.CASES:
            response = io.BytesIO(b'{"message":{"content":"OK"}}\n{"done":true,"eval_duration":2000000000,"eval_count":40}\n')
            ps = io.BytesIO(json.dumps({"models":[{"name":speed.MODEL,"size":100,"size_vram":77}]}).encode())
            with patch.object(speed, "urlopen", side_effect=[response, ps]) as mock:
                row = speed.measure(case, "same")
                options = json.loads(mock.call_args_list[0].args[0].data)["options"]
                self.assertEqual(options, dict(num_ctx=4096, num_predict=96, seed=42,
                                               temperature=0, **speed.CASES[case]))
                self.assertEqual(row["tokens_s"], 20)
                self.assertEqual(row["placement"]["size_vram"], 77)

    def test_missing_timing(self):
        with patch.object(speed, "urlopen", return_value=io.BytesIO(b'{"done":true}\n')):
            with self.assertRaises(RuntimeError):
                speed.measure("default", "test")

    def test_length_guidance(self):
        def prompt(q):
            return core.prepare("", q, True, False, False)[0]
        self.assertIn("3-5", prompt("Explain caching"))
        self.assertNotIn("3-5", prompt("Write Python to compute a histogram"))
        self.assertIn("complete implementation", prompt("Write Python to compute a histogram"))
