import asyncio
import json
import unittest
from unittest.mock import AsyncMock, patch

from tools import handbook_live as live


class HandbookTests(unittest.TestCase):
    def test_stream_filters_old_requests_and_handles_ping(self):
        ws = AsyncMock()
        ws.recv.side_effect = [json.dumps(dict(type=k, payload=p)) for k, p in [
            ("ping", {}),
            ("answer.generating", {"request_id": "new"}),
            ("answer.generated", {"request_id": "old", "answer": "wrong"}),
            ("answer.streamed", {"request_id": "new", "delta": "hi"}),
            ("answer.generated", {"request_id": "new", "answer": "hi there"}),
        ]]
        data, first, total = asyncio.run(live.ask(ws, "Question?"))
        self.assertEqual(data["answer"], "hi there")
        self.assertLessEqual(first, total)
        self.assertEqual(json.loads(ws.send.await_args_list[0].args[0])["payload"],
                         {"question": "Question?", "source": "manual"})
        self.assertEqual(json.loads(ws.send.await_args.args[0])["type"], "pong")

    def test_flags(self):
        flags = live.review(9, {"answer": "Generic software",
                               "generation_metrics": {"finish_reason": "length"}}, 2)
        self.assertIn("check next", flags)
        self.assertIn("token limit", flags)
        self.assertIn("missing or slow first chunk", flags)

    def test_reject_incomplete_pdf(self):
        with patch.object(live, "extract_text", return_value="001. Question?\nAnswer"):
            with self.assertRaises(ValueError):
                live.read_pairs("short.pdf")
