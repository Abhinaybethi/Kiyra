"""Optional private handbook replay. Set KIYRA_HANDBOOK to a PDF (pdftotext) or text export."""
import asyncio
import json
import os
from pathlib import Path
import re
import subprocess

import pytest

from realtime.answer_scope import scoped_type
from realtime.question_analyzer import analyze_question
from realtime.prompts import answer_type
from realtime.formatting import definition_topics


@pytest.mark.parametrize("suffix, code", [("?", False), ("? Show the code.", True)])
def test_retrospective(suffix, code):
    q = "How did you initially implement the leaderboard" + suffix
    a = analyze_question(q)
    kind = scoped_type(q, a, answer_type(q, a))
    assert (kind == "coding" or a.requires_code) == code


def questions(path):
    text = (subprocess.check_output(["pdftotext", "-layout", str(path), "-"]).decode()
            if path.suffix.lower() == ".pdf" else path.read_text(encoding="utf-8"))
    rows = re.findall(r"^ *(\d{3})\. (.+)$", text, re.M)
    assert [int(n) for n, _ in rows] == list(range(1, 113))
    return [q.strip() for _, q in rows]


@pytest.mark.skipif(not os.getenv("KIYRA_HANDBOOK"), reason="Local handbook not supplied")
@pytest.mark.asyncio
async def test_handbook_session(monkeypatch):
    from test_interview_listening_mode import make_session, session_mod
    monkeypatch.setattr(session_mod, "retrieve_context_sync", lambda *a, **kw: ("", {}))
    session = make_session()
    session._portfolio = ("expense",)
    session._interview_brief = "Expense Tracker project"
    prompts = []
    session._trace_prompt_boundary = lambda *args: prompts.append(args)
    issues = []
    for number, q in enumerate(questions(Path(os.environ["KIYRA_HANDBOOK"])), 1):
        before = session._answers_generated
        await session._handle_text_message(json.dumps({"type": "turn.send", "payload": {"text": q}}))
        await asyncio.wait_for(session._answer_task, 5)
        assert len(prompts) == number and session._answers_generated == before + 1, number
        question, _, a, system, user = prompts[-1]
        if a.requires_code or a.qtype in ("sql", "debugging", "coding"):
            issues.append((number, a.qtype))
        topics = definition_topics(q)
        if topics:
            assert all(topic.lower() in user.lower() for topic in topics), number
        elif question.lower().rstrip("?.") not in user.lower():
            issues.append((number, "missing question"))
    assert not issues, issues

def test_shared_nouns():
    assert definition_topics("What are primary and foreign keys?") == ["primary keys", "foreign keys"]
    assert definition_topics("What is vertical and horizontal scaling?") == ["vertical scaling", "horizontal scaling"]
