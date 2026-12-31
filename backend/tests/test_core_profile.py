import asyncio
import io
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from tools import core_check as check
from realtime import core, qwen_candidate as candidate
import core_probe


class ProfileTests(TestCase):
    def setUp(self):
        env = patch.dict(os.environ, KIYRA_CORE="coder", KIYRA_V5="0", KIYRA_V6="0")
        env.start()
        self.addCleanup(env.stop)
        self.provider = SimpleNamespace(provider_label="ollama", model_name=core.MODELS["coder"])

    def test_compact_eligibility(self):
        def eligible(q, project=False, follow=False):
            return candidate.eligible(self.provider, q, SimpleNamespace(project_related=project),
                                      SimpleNamespace(followup=follow), "coding", "auto")
        self.assertTrue(eligible("Write JavaScript to sum a list"))
        self.assertFalse(eligible("What about SQL?", follow=True))
        self.assertFalse(eligible("Describe authentication", project=True))
        self.assertFalse(eligible("Explain your project"))
        os.environ["KIYRA_CORE"] = ""
        self.assertFalse(eligible("Write JavaScript to sum a list"))

    def test_profile_validation(self):
        os.environ["KIYRA_CORE"] = "4b"
        self.assertFalse(core.active(self.provider))
        os.environ["KIYRA_CORE"] = "typo"
        with self.assertRaises(ValueError):
            core.profile()

    def test_offline_sources(self):
        for i, q in enumerate(check.QUESTIONS[:-1]):
            with self.subTest(q=q):
                system, sources = core.prepare("OLD", q, True, False, False)
                self.assertIn(core.SOURCES[i], sources)
                self.assertNotIn("OLD", system)
                self.assertLessEqual(len(sources), 2)
        self.assertFalse(core.retrieve("How does a compiler work?"))

    def test_preserve_project_and_context(self):
        for project in [True, False]:
            system, sources = core.prepare("Use existing context", "React useEffect", False, project, False)
            self.assertTrue(system.startswith("Use existing context"))
            self.assertEqual(bool(sources), not project)
        self.assertIn("never invent", core.prepare("", "", False, True, False)[0])

    def test_provider_factory(self):
        from ai.provider import get_provider
        class ConflictingDB:
            def query(self, *args):
                raise AssertionError("Profile should bypass saved provider selection")
        provider = get_provider(db=ConflictingDB())
        self.assertTrue(core.active(provider))
        self.assertEqual(provider._base_url, "http://127.0.0.1:11434")

    def test_validation(self):
        q = "Write SQL for stores(id, price)"
        self.assertTrue(core.warnings(q, "SELECT name FROM stores", True))
        self.assertFalse(core.warnings(q, "SELECT price FROM stores", True))
        self.assertTrue(core.warnings("Explain complexity", "return a", True))
        self.assertTrue(core.warnings("Write JS", "Just use an array", True))
        for q in check.QUESTIONS[5], check.QUESTIONS[7]:
            self.assertTrue(core.warnings(q, "Example response.", False))
            self.assertIn("complete implementation", core.prepare("", q, True, False, False)[0])
        self.assertTrue(core.warnings("", "```js", False))
        self.assertEqual(candidate.exact(check.QUESTIONS[-1]), "9")

    def test_desktop(self):
        for profile, model in core.MODELS.items():
            os.environ["KIYRA_CORE"] = profile
            reply = io.BytesIO(b'{"done":true,"message":{"content":"OK"}}')
            with patch.object(core_probe, "urlopen", return_value=reply) as call:
                self.assertTrue(core_probe.probe()[0])
                data = json.loads(call.call_args.args[0].data)
                self.assertEqual(data["model"], model)
                self.assertEqual("think" in data, profile == "4b")
        with patch.object(core_probe, "urlopen", return_value=io.BytesIO(b'{}')):
            with self.assertRaisesRegex(RuntimeError, "mismatch"):
                core_probe.verify_backend("http://localhost:8000")
        with patch.object(core_probe, "urlopen", side_effect=OSError("offline")):
            self.assertFalse(core_probe.probe()[0])

    def test_smoke_report(self):
        async def generate(provider, q, pipeline):
            exact = candidate.exact(q)
            check.answer_path.audit.get()["runtime"] = dict(
                profile="coder", model=provider.model_name,
                route="computed" if exact else "compact", sources=core.retrieve(q))
            return dict(answer=exact or "Example", first=.5, total=1, finish="stop", warnings=[])
        with tempfile.TemporaryDirectory() as folder, patch.object(check.blind, "generate", generate):
            path = Path(folder)/"live.json"
            self.assertEqual(asyncio.run(check.check(self.provider, path)), 0)
            self.assertEqual(len(json.loads(path.read_text(encoding="utf8"))), 9)

    def test_session_to_ollama(self):
        import httpx
        from ai.provider import get_provider
        sent = []

        def respond(request):
            sent.append(json.loads(request.content))
            return httpx.Response(200, json={"message": {"content": "Example response."},
                                             "done": True, "done_reason": "stop"})

        client = httpx.AsyncClient(transport=httpx.MockTransport(respond))
        with patch("ai.provider.httpx.AsyncClient", return_value=client):
            row = asyncio.run(check.blind.generate(get_provider(), check.QUESTIONS[2], True))
        self.assertEqual(len(sent), 1)
        payload = sent[0]
        self.assertEqual(payload["model"], "qwen2.5-coder:7b")
        self.assertNotIn("think", payload)
        self.assertNotIn("num_batch", payload["options"])
        self.assertNotIn("num_ubatch", payload["options"])
        self.assertIn("foreign key on the target", payload["messages"][0]["content"])
        self.assertIn(check.QUESTIONS[2], payload["messages"][-1]["content"])
        self.assertEqual(row["finish"], "stop")
        self.assertEqual(row["streamed"], row["answer"])
