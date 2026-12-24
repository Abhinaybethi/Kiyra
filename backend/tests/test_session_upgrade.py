import asyncio
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace as Record
import unittest
from unittest.mock import Mock, AsyncMock, patch
import sys

from realtime.adaptive import mode_for, retrieval_query, grounding


def module(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


here = Path(__file__).resolve().parent
desktop = here.parents[1] / "desktop"
tools = module(desktop / "session_tools.py")
practice = module(here / "integration" / "live_readiness.py")


class SessionUpgrade(unittest.TestCase):
    def test_auto(self):
        for q, expected in [("What is JWT?", "short"), ("Why use that?", "short"),
                            ("Compare JWT vs sessions", "medium"),
                            ("Explain the architecture", "detailed")]:
            self.assertEqual(mode_for("auto", q, "conceptual", True), expected)
            self.assertEqual(mode_for("medium", q, "conceptual"), "medium")

    def test_followup(self):
        r = Record(followup=True, referent="PM2", topic="", resolved_question="Why?")
        self.assertIn("PM2", retrieval_query("Why?", r))
        r.resolved_question = "Why PM2?"
        self.assertEqual(retrieval_query("Why?", r), "Why PM2?")
        r.followup = False
        self.assertEqual(retrieval_query("What is S3?", r), "What is S3?")

    def test_missing_evidence(self):
        rule = grounding(Record(project_related=True), "", "", Record(followup=False))
        self.assertIn("unverified", rule)

    def test_consent(self):
        state = tools.SessionTools()
        event = dict(text="We decided to use S3.")
        state.observe("transcript.segment", event)
        self.assertFalse(state.rows)
        state.enabled = True
        for other in [dict(duplicate=True), dict(source="typed"), {}]:
            state.observe("transcript.segment", dict(event, **other))
        self.assertEqual(len(state.rows), 1)
        self.assertIn("Possible decisions", tools.minutes(state.rows))

    def test_check(self):
        state = tools.SessionTools()
        for source in ["manual", "send"]:
            state.observe("transcript.segment", dict(text="Why?"))
            state.observe("answer.generating", dict(question="Why?", request_id="b", source=source))
            state.observe("answer.generated", dict(answer="old", request_id="a"))
            self.assertIn("No verified", state.result)
            state.observe("answer.generated", dict(answer="ok", request_id="b"))
            self.assertEqual("received" in state.result, source == "send")
        state.reset()
        self.assertFalse(state.stt)

    def test_bank(self):
        cases = list(practice.bank())
        self.assertEqual(len(cases), 500)
        self.assertEqual(len({tuple(turns) for _, turns in cases}), 500)
        self.assertEqual(sum(len(q) == 2 for _, q in cases), 50)

    def test_supervisor(self):
        with patch.dict(sys.modules, llama_server=Record(ModelServerLauncher=Mock())):
            watch = module(desktop / "watch_model.py")
        owned = Mock(started_here=True)
        reused = Mock(started_here=False, manager=None)
        for launcher in (owned, reused):
            launcher.ensure.return_value = (True, "available")
            launcher.probe_generation.return_value = (True, "ready")
        owned.proc.poll.return_value = 1
        factory = Mock(side_effect=[owned, reused])
        self.assertEqual(watch.supervise(factory, Mock()), 0)
        owned.proc.wait.assert_called_once()
        reused.ensure.assert_called_once_with(prefer_gpu=False)
        reused.stop.assert_not_called()

    def test_stream(self):
        events = [
            ("answer.generating", dict(request_id="q")),
            ("answer.generated", dict(request_id="stale", answer="wrong")),
            ("answer.streamed", dict(request_id="q", delta="abc")),
            ("answer.generated", dict(request_id="q", answer="abc")),
        ]
        ws = AsyncMock()
        ws.recv.side_effect = [json.dumps(dict(type=k, payload=v)) for k, v in events]
        result = asyncio.run(practice.ask(ws, "question"))
        self.assertEqual(result["answer"], "abc")
        self.assertIsNotNone(result["first_ms"])


class LiveReadiness(unittest.TestCase):
    def test_audio_evidence_and_expiry(self):
        state = tools.SessionTools()
        with patch.object(tools.time, "monotonic", return_value=50) as clock:
            for n in range(3):
                state.last_frame = clock.return_value
                state.observe("transcript.segment", dict(text="Explain PM2"))
                state.observe("answer.generating", dict(source="send", question="Explain PM2", request_id=str(n)))
                state.observe("session.error", dict(request_id="old"))
                clock.return_value += 0.4
                state.observe("answer.streamed", dict(request_id=str(n), delta="PM2"))
                clock.return_value += 0.5
                state.observe("answer.generated", dict(request_id=str(n), answer="PM2 manages processes"))
            self.assertEqual(state.clean, 3)
            self.assertIn("passed", state.summary(True, 0))
            self.assertIn("dropped", state.summary(True, 1))
            self.assertIn("Disconnected", state.summary(False, 0))
            clock.return_value += 181
            self.assertIn("expired", state.summary(True, 0))

    def test_rejected_audio(self):
        state = tools.SessionTools()
        state.observe("listening.started", dict(turn_id="t2"))
        state.observe("transcript.segment", dict(text="Old", turn_id="t1"))
        self.assertIsNone(state.turn)
        state.observe("transcript.segment", dict(text="New", turn_id="t2"))
        state.observe("answer.generating", dict(source="send", question="New", request_id="a"))
        state.observe("session.error", dict(request_id="a"))
        state.observe("answer.generated", dict(request_id="a", answer="late"))
        self.assertIn("interrupted", state.result)
        self.assertEqual(state.clean, 0)

    def test_grounding_warning(self):
        from realtime.adaptive import evidence_warnings
        project = Record(project_related=True, intent="project")
        self.assertTrue(evidence_warnings(project, " ", None))
        self.assertFalse(evidence_warnings(project, "", "verified source"))
        self.assertFalse(evidence_warnings(Record(project_related=False, intent="technical_concept"), "", ""))

    def test_deployment_concepts(self):
        from realtime.prompts import live_prose_request
        from realtime.question_analyzer import analyze_question
        for q, term in [("What is PM2?", "process manager"), ("Compare Nginx and PM2.", "reverse proxy")]:
            system, _, _ = live_prose_request("initial", "context", 500, question=q,
                analysis=analyze_question(q), resolution=Record(followup=False), qtype="conceptual")
            self.assertIn(term, system)

    def test_send_deadline_counts_pre_generation_wait(self):
        state = tools.SessionTools()
        with patch.object(tools.time, "monotonic", return_value=90) as clock:
            state.observe("transcript.segment", dict(text="Why?"))
            state.observe("local.send", {})
            clock.return_value += 3
            state.last_frame = clock.return_value
            state.observe("answer.generating", dict(source="send", question="Why?", request_id="b"))
            state.observe("answer.streamed", dict(request_id="b", delta="Because"))
            state.observe("answer.generated", dict(request_id="b", answer="Because"))
            self.assertIn("slow first chunk", state.result)
            self.assertEqual(state.clean, 0)
