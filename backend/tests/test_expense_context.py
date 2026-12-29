import json
import asyncio
from types import SimpleNamespace

import pytest
from realtime import expense_context as ec


def test_boundaries():
    assert not ec.lookup([], "", "Explain your deployment")
    assert not ec.lookup(["expense"], "", "How did you deploy Cove?")
    assert not ec.lookup(["expense", "chat"], "", "What is middleware?")
    assert not ec.lookup(["expense"], "", "Explain Git commit and rollback")
    turns = [SimpleNamespace(question="How did you implement premium checkout?", followup=False)]
    assert ec.lookup(["expense"], "", "How does it fail?", turns, True) == ("payments",)
    assert ec.lookup(["expense"], "", "How do you keep expense totals correct?") == ("totals",)


@pytest.mark.asyncio
async def test_chunks():
    async def tokens():
        for part in ("I used Fl", "ask. ", "More unsupported text"):
            yield part
    issues = []
    result = "".join([p async for p in ec.guarded(tokens(), ("ai",), issues)])
    assert "MiniLM" in result and "Flask" not in result and issues
    assert "".join([p async for p in ec.guarded(tokens(), (), [])]).startswith("I used Flask.")


@pytest.mark.asyncio
@pytest.mark.parametrize("event", ["generate_answer", "turn.send"])
async def test_live_project(event):
    from test_interview_listening_mode import FakeProvider, make_session
    prompts = []

    class Provider(FakeProvider):
        async def complete(self, messages, **kw):
            prompts.append(messages[-1]["content"])
            return await super().complete(messages, **kw)

        async def _stream(self):
            for tok in ["I used a spread", "sheet for totals. "]:
                yield tok

    session = make_session(provider=Provider())
    session._portfolio = ("expense",)
    q = "How do you maintain accurate total expenses?"
    await session._handle_text_message(json.dumps({"type":event, "payload":{"question":q,"text":q}}))
    await asyncio.wait_for(session._answer_task, 5)
    assert "users.total_expense" in prompts[0]
    result = [e["payload"] for e in session.ws.sent if e["type"] == "answer.generated"][-1]
    assert "users.total_expense" in result["answer"]
    assert result["quality_warnings"]
    assert "spreadsheet" not in json.dumps(session.ws.sent)


def test_analogy_and_other_project_history():
    assert not ec.conflict("Locks work like a shared spreadsheet.", ("transaction",))
    assert not ec.conflict("We did not use React.", ("mvc",))
    assert ec.conflict("We used React.", ("mvc",))
    assert not ec.lookup(["expense"], "", "Compare React vs Express")
    _, prompt = ec.prompt("Explain login", ("auth",), "Explain Cove chat")
    assert "Cove" not in prompt


@pytest.mark.asyncio
async def test_speculative_prompt(monkeypatch):
    from test_session_streaming import FakeProvider, make_session
    seen = []

    class Provider(FakeProvider):
        async def complete(self, messages, **kw):
            seen.append(messages[-1]["content"])
            return await super().complete(messages, **kw)

    session = make_session(Provider())
    session._portfolio = ("expense",)
    session._current_request_id = "test"
    session._spec_released = True
    await asyncio.wait_for(session._speculate_answer("How does payment integration work?", "test", 1.0), 3)
    assert "Cashfree" in seen[0] and "pending order" in seen[0]


def test_focus_and_examples():
    assert not ec.lookup(["expense"], "Cove group chat", "How did you deploy it?")
    assert ec.lookup(["expense"], "", "Explain expense tracker MVC")[0] == "mvc"
    assert not ec.conflict("A service uses a microservices architecture.", ("deployment",))
    assert ec.conflict("Our project uses microservice architecture.", ("deployment",))
    assert ec.conflict("I reduced latency by 50%.", ("totals",))
