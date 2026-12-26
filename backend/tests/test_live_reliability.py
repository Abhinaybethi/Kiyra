"""Focused regression checks without a model, GUI, credentials or audio device."""
import asyncio
import io
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from realtime.formatting import answer_issues
from realtime.memory import ContextBuilder, SessionMemory, Turn
from realtime.question_analyzer import analyze_question

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "desktop"))


def test_missing_content():
    assert answer_issues("Node.js runs JS", "What is Node.js and Express.js?", "conceptual") == [
        "Missing topic: Express.js"]
    assert len(answer_issues("Just use a map.", "Two Sum", "coding")) == 3
    assert not answer_issues("```js\nreturn 0;\n```\nTime O(1), space O(1)", "", "coding")


def test_followup_and_topic_switch():
    memory = SessionMemory()
    memory.record_turn(Turn("Explain indexing", "Earlier detail.", topic="indexing"))
    for query in ("Why?", "How?", "Give me an example."):
        assert memory.resolve(query).followup
        assert memory.resolve(query).referent == "indexing"
    question = "What is middleware?"
    resolved = memory.resolve(question)
    assert not resolved.followup
    prompt = ContextBuilder.assemble(question=question, candidate_name="Test",
                                     context="", memory=memory, resolution=resolved)
    assert "A (earlier, for reference only)" not in prompt
    assert "CURRENT QUESTION" in prompt
    prev = analyze_question("Write a JavaScript function to sort an array.")
    assert prev.requires_code
    assert not analyze_question("Why?", followup=True, previous=prev).requires_code
    assert not analyze_question("Tell me about product management", previous=prev).requires_code


def test_project_grounding_instructions():
    analysis = analyze_question("Explain your Expense Tracker project",
                                project_names=["Expense Tracker"])
    assert analysis.project_related
    prompt = ContextBuilder.assemble(question="Explain your Expense Tracker project",
                                     candidate_name="Test", memory=None, context="Resume: built UI",
                                     project_evidence="Expense Tracker: API", analysis=analysis)
    assert "Resume: built UI" in prompt and "Expense Tracker: API" in prompt
    assert "Never infer authorship" in prompt


@pytest.mark.parametrize("content,ok", [("OK", True), (" ", False), (None, False)])
def test_startup_inference(monkeypatch, content, ok):
    import llama_server as server
    def fake(req, timeout):
        assert req.full_url.endswith("/v1/chat/completions")
        assert json.loads(req.data)["max_tokens"] == 8
        return io.BytesIO(json.dumps({"choices": [{"message": {"content": content}}]}).encode())
    monkeypatch.setattr(server.urllib.request, "urlopen", fake)
    assert server.ModelServerLauncher().probe_generation()[0] is ok


def test_manual_crop(monkeypatch):
    import screenshot_capture as sc
    from PIL import Image
    grab = MagicMock(return_value=Image.new("RGB", (200, 40)))
    monkeypatch.setattr(sc.ImageGrab, "grab", grab)
    capture = sc.ScreenshotCapture()
    for invalid in (None, (0, 0, 0, 1), (20, 20, 10, 10)):
        with pytest.raises(ValueError):
            capture.capture_region(invalid)
    shot = capture.capture_region((-10, 10, 190, 50))
    grab.assert_called_once_with(bbox=(-10, 10, 190, 50), all_screens=True)
    assert Image.open(io.BytesIO(shot.image_bytes)).size == (400, 80)


def test_five_voice_turns_clear_and_stale_segment():
    import stealth_overlay as ui
    app = object.__new__(ui.StealthOverlayApp)
    app._transcript_history = []
    app._live_transcript = app._live_partial = ""
    app._start_timer = MagicMock()
    app._safe_after = lambda fn: fn()
    app._listening_mode = True
    app._listening_panel = MagicMock()
    app._render_history = MagicMock()
    app._assistant_state = "ready"
    app._send_ws_message = MagicMock(return_value=True)
    app.txt_live = MagicMock()
    app.text_primary = app.text_secondary = "white"
    for index in range(5):
        turn = str(index)
        app._ui_listening_started({"turn_id": turn})
        app._ui_transcript_partial({"text": "Question"})
        app._ui_transcript_segment({"turn_id": turn, "current": "Question " + turn})
    assert app.txt_live.insert.call_args.args[1] == "Question 4"
    assert app._live_transcript == "Question 4"
    app.clear_inputs()
    app._ui_transcript_segment({"turn_id": "4", "current": "Late"})
    assert not app._live_transcript and not app._transcript_history
    assert app._listening_active


def test_empty_answer_ends_busy_state():
    import stealth_overlay as ui
    app = MagicMock(spec=ui.StealthOverlayApp)
    app._assistant_state = "generating"
    app._live_transcript = "Retry me"
    app._stable_answer_txt = None
    app.lbl_inference = MagicMock()
    app._safe_after = lambda fn: fn()
    app._is_stale_request.return_value = False
    app._ui_turn_error = lambda payload: ui.StealthOverlayApp._ui_turn_error(app, payload)
    ui.StealthOverlayApp._ui_update_answer(app, {"answer": "  "})
    assert app._assistant_state == "ready"
    app._set_send_enabled.assert_called_once_with(True)
    assert "No answer" in app._render_answer.call_args.args[0]["answer"]


def test_reconnect_joins_sibling(monkeypatch):
    import stealth_overlay as ui
    async def run():
        app = object.__new__(ui.StealthOverlayApp)
        app.auth_token, app.dev_bypass = None, True
        app.api_url, app.session_id = "http://localhost:8000", 1
        app._assistant_state = "ready"
        app._stop_event = asyncio.Event()
        app._ui_set_status = MagicMock()
        ended = []
        async def sender():
            try:
                await asyncio.Event().wait()
            finally:
                ended.append(True)
        async def receiver():
            if len(ended) == 1:
                app._stop_event.set()
        app._ws_sender, app._ws_receiver = sender, receiver
        connect = MagicMock()
        monkeypatch.setattr(ui.websockets, "connect", connect)
        await asyncio.wait_for(app._ws_main(), 4)
        assert len(ended) == 2 and connect.call_count == 2
        assert app.websocket is None and not app.ws_connected
    asyncio.run(run())


def test_lookups_overlap():
    from realtime.session import LiveSession
    async def run():
        both = asyncio.Event()
        async def rag(*args, **kwargs):
            await both.wait()
            return "resume", "local"
        async def github(*args, **kwargs):
            both.set()
            return "repo", "hit", None
        app = SimpleNamespace(_bounded_rag=rag, _github_evidence=github)
        result = await LiveSession._live_context(
            app, "test", SimpleNamespace(resolved_question="test"),
            SimpleNamespace(project_related=True), None, None, 4, 2000, "conceptual")
        assert result[:3] == ("resume", "local|hit", "repo")
    asyncio.run(run())


def test_ordinal_followup_and_voice_spellings():
    memory = SessionMemory()
    memory.record_turn(Turn("Explain node js and express js", "Two tools."))
    resolution = memory.resolve("Give an example of the second one.")
    assert resolution.followup and resolution.referent == "Express.js"
    assert resolution.resolved_question == "Give an example of Express.js."


def test_arrow_everywhere_except_region():
    import stealth_overlay as ui
    for original in ("xterm", "hand2", "sizing", "", "crosshair"):
        widget = MagicMock()
        widget.keys.return_value = ["cursor"]
        widget.cget.return_value = original
        ui.StealthOverlayApp._overlay_cursor(SimpleNamespace(widget=widget))
        if original == "crosshair":
            widget.configure.assert_not_called()
        else:
            widget.configure.assert_called_once_with(cursor="arrow")


def test_live_prose_budgets():
    from realtime.prompts import live_prose_request
    memory = SessionMemory()
    def prompt(q, kind="conceptual"):
        return live_prose_request("full", "context", 810, question=q,
                                  analysis=analyze_question(q), resolution=memory.resolve(q), qtype=kind)
    assert prompt("What is JavaScript?")[2] == 190
    assert prompt("Explain middleware in Express.")[2] == 190
    assert prompt("What is Node.js and Express.js?")[2] == 160
    assert prompt("What is curring and throtlling?")[2] == 160
    memory.record_turn(Turn("What is curring and throtlling?", "Two techniques."))
    _, question, limit = prompt("Give an example of the second technique.")
    assert "Throttling" in question and limit == 96
    for q in ("What is your project?", "Explain closures in depth",
              "What is Node.js and how does it work?", "Explain the system design"):
        assert prompt(q) == ("full", "context", 810)
    assert prompt("Write a JS function", "coding")[2] == 810


def test_heading_variants():
    from realtime.formatting import live_answer
    text = ("Node.js\nDefinition\nA JavaScript runtime.\nWorking Mechanism\nRuns with V8.\n\n"
            "Express.js\nDefinition\nA web framework.\nDetails\nRoutes requests.")
    result = live_answer(text, "What is Node.js and Express.js?", "conceptual", False)
    assert result.count("Definition:") == result.count("Details:") == 2
    assert "Runs with V8." in result and "Routes requests." in result


def test_checker_timeout_continues_into_voice(monkeypatch, capsys):
    import check_live as check
    from unittest.mock import AsyncMock
    sockets = []
    async def connect(*args, **kwargs):
        ws = AsyncMock()
        sockets.append(ws)
        return ws
    async def receive(ws, targets):
        if "answer.generated" in targets:
            if ws is sockets[0]:
                await asyncio.sleep(10)
            return "answer.generated", {"answer": "index"}
        return next(iter(targets)), {"live_prose_version": 1}
    monkeypatch.setattr(check, "QUESTIONS", (("One", ("one",), 5), ("Two", ("two",), 5),
                                             ("Three", ("three",), 5)))
    monkeypatch.setattr(check, "VOICE", (("What is an index?", "index"),))
    monkeypatch.setattr(check, "ModelServerLauncher", lambda: SimpleNamespace(
        probe_generation=lambda: (True, "ok")))
    monkeypatch.setattr(check, "_create_live_session", lambda *a, **kw: 123)
    monkeypatch.setattr(check.websockets, "connect", connect)
    monkeypatch.setattr(check, "receive", receive)
    monkeypatch.setattr(check, "speak", AsyncMock())
    args = SimpleNamespace(code=False, voice=True, voice_only=False, timeout=.02, show_answers=False)
    with pytest.raises(SystemExit, match="Review turns"):
        asyncio.run(check.run(args))
    assert len(sockets) == 2 and sockets[0].close.await_count == 1
    check.speak.assert_awaited_once()
    assert "TimeoutError" in capsys.readouterr().out


def test_vulkan_per_layer_evidence(tmp_path):
    from llama_server import LlamaCppServerManager
    path = tmp_path / "probe"
    path.write_text("layer 0 assigned to device Vulkan1\nlayer 1 assigned to device CPU")
    assert LlamaCppServerManager()._offload_evidence(str(path))["offloaded_count"] == 1


def test_stream_metrics_preserve_text():
    from ai.provider import BonsaiProvider
    import httpx

    async def run():
        def handler(request):
            assert "stream_metrics" not in json.loads(request.content)
            rows = [{"choices": [{"delta": {"content": "Hello"}}]},
                    {"choices": [{"delta": {}, "finish_reason": "length"}],
                     "timings": {"predicted_per_second": 8.5}}]
            return httpx.Response(200, text="".join("data: " + json.dumps(r) + "\n\n"
                                                   for r in rows) + "data: [DONE]\n")
        provider = BonsaiProvider(base_url="http://127.0.0.1:8080/v1", model="bonsai-8b")
        metrics = {}
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            provider._client = client
            stream = await provider.complete([], stream=True, stream_metrics=metrics)
            assert [part async for part in stream] == ["Hello"]
        assert metrics == {"finish_reason": "length", "tokens_per_second": 8.5}
    asyncio.run(run())
