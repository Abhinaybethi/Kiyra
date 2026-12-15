import asyncio
import unittest

from realtime.live_context import collect_context


class ContextTests(unittest.IsolatedAsyncioTestCase):
    async def test_parallel_join(self):
        started = asyncio.Barrier(2)

        async def resume():
            await started.wait()
            return "resume", "hit"

        async def project():
            await started.wait()
            return "code", "github", None

        result = await asyncio.wait_for(collect_context(resume(), project()), 1)
        self.assertEqual(result, ("resume", "hit|github", "code"))

    async def test_timeout_keeps_project(self):
        result = await collect_context(
            asyncio.sleep(10), asyncio.sleep(0, result=("code", "github", None)),
            timeout=0.01)
        self.assertEqual(result, ("", "no-rag-fastpath|github", "code"))

    async def test_general(self):
        result = await collect_context(asyncio.sleep(0, result=("resume", "hit")))
        self.assertEqual(result, ("resume", "hit", ""))

    async def test_cancel(self):
        ready = asyncio.Barrier(3)
        stopped = []

        async def lookup(source):
            try:
                await ready.wait()
                await asyncio.sleep(10)
            finally:
                stopped.append(source)

        parent = asyncio.create_task(collect_context(lookup("rag"), lookup("github")))
        await asyncio.wait_for(ready.wait(), 1)
        parent.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await parent
        self.assertCountEqual(stopped, ["rag", "github"])
