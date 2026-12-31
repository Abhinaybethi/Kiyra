import contextlib
import io
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from realtime import technical_v6 as v
from realtime.qwen_candidate import exact
from tools import qwen_trial as t


@patch.dict(os.environ, KIYRA_V6="1", KIYRA_V5="1", KIYRA_V4="1", KIYRA_V3="0")
class V6(unittest.IsolatedAsyncioTestCase):
    def test_notes(self):
        for q, phrase in (("React effect subscription", "cleanup"),
                          ("useMemo", "Object.is"), ("next('route')", "skips"),
                          ("a Promise chain", "asynchronously"), ("SQL union", "duplicate"),
                          ("precision", "undefined"), ("SQL having", "groups")):
            self.assertIn(phrase, v.augment("base", q))
            self.assertTrue(v.retrieve(q)[0][0].startswith("https://"))
        self.assertEqual(v.augment("base", "Describe DNS"), "base")
        self.assertEqual(v.retrieve("generator.next()"), [])
        self.assertNotIn("Object.is", v.augment("base", "useMemo", True))
        self.assertTrue(v.warnings("Correction: another result"))
        with patch.dict(os.environ, KIYRA_V6="0"):
            self.assertEqual(v.augment("base", "useMemo"), "base")
            self.assertFalse(v.warnings("Correction: another result"))

    def test_schema(self):
        tables = v.schema("Write SQL using sales(id, amount) and fees(sale_id, cost).")
        self.assertEqual(len(tables), 2)
        self.assertIsNone(v.sql_error(tables, "SELECT s.amount,f.cost FROM sales s JOIN fees f ON f.sale_id=s.id"))
        self.assertIn("no such column", v.sql_error(tables, "SELECT price FROM sales"))
        self.assertIn("no such table", v.sql_error(tables, "SELECT id FROM invoices"))
        self.assertIsNone(v.sql_error(tables, "SELECT SUM(amount) FROM sales"))

    async def test_stream(self):
        async def tokens():
            yield "```sql\nSELECT id "
            yield "FROM invented;\n```"
        issues = []
        async def collect():
            return [s async for s in v.guard(tokens(), "Write SQL for assets(id, name)", issues)]
        self.assertNotIn("SELECT", "".join(await collect()))
        self.assertEqual(issues, ["SQL schema mismatch"])
        with patch.dict(os.environ, KIYRA_V6="0"):
            self.assertEqual(len(await collect()), 2)

    def test_questions(self):
        rows = t.bank()
        self.assertEqual(len(rows), 100)
        self.assertEqual(sum(bool(v.schema(q)) for q,_ in rows), 10)
        self.assertEqual(sum(exact(q) is not None for q,_ in rows), 10)
        self.assertTrue(all(all(c) for _, c in rows))

    async def test_trial(self):
        calls = []
        class Provider:
            def __init__(self, **kwargs):
                pass
            async def complete(self, *args, **kwargs):
                return "OK"
        async def generate(provider, q, pipeline):
            calls.append((q, pipeline, os.getenv("KIYRA_V5"), os.getenv("KIYRA_V6")))
            return dict(answer="ok", streamed="ok", first=.3, total=1, finish="stop", warnings=[])
        modules = {"ai.provider": SimpleNamespace(OllamaProvider=Provider),
                   "config": SimpleNamespace(settings=SimpleNamespace(answer_mode="auto", ollama_num_ctx=4096))}
        with tempfile.TemporaryDirectory() as tmp, patch.dict(sys.modules, modules), \
                patch.object(t.b,"local_models",return_value={t.MODEL:"mock"}), \
                patch.object(t.b,"generate",generate), patch.object(t.subprocess,"check_output",return_value="trial"), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            root = Path(tmp)
            await t.run(root)
            self.assertEqual(len(calls),200)
            for i in range(0,200,2):
                self.assertEqual(calls[i][:3],(calls[i+1][0],True,"1"))
                self.assertEqual({c[3] for c in calls[i:i+2]}, {"0","1"})
            self.assertEqual(t.b.read(root/"manifest.json")["version"],6)
            packet = t.b.read(root/"review.json")
            for row in packet:
                row.update(accurate=True, complete=True, no_invented_claims=True, met=[True]*len(row["checks"]))
            t.b.write(root/"graded.json",packet)
            t.score(root,root/"graded.json")
            self.assertIn("technical 90 questions",out.getvalue())
            self.assertIn("JS/SQL supported 6 questions",out.getvalue())
            self.assertIn("calculation 4 questions",out.getvalue())
