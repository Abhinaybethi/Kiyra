import pytest
from realtime.answer_scope import direct, guide, normalize_terms, scoped_type
from realtime.interview_turn import focus
from realtime.prompts import answer_type
from realtime.question_analyzer import analyze_question


def route(q):
    q = focus(normalize_terms(q))
    a = analyze_question(q)
    kind = scoped_type(q, a, answer_type(q, a))
    system, _ = guide("", "", q, a)
    return kind, system


def test_protocols_and_experience():
    answer = direct("What do RAG? MCP and A2A mean?")
    assert "Model Context Protocol" in answer and "Agent2Agent" in answer
    assert not direct("What do MCP and A2A mean? Compare their transports.")
    assert "fresher" in direct("Working day at past companies? I am a fresher")
    assert not direct("Working day at past companies?")
    assert route("Which code editor do you use?")[0] == "behavioral"


@pytest.mark.parametrize("q, note", [
    ("How would you implement a resumable upload with retries?", "IndexedDB"),
    ("How do you manage a WebSocket connection in React?", "useEffect"),
    ("How do you prevent React Hook Form re-renders?", "useWatch"),
    ("Pages Router versus App Router?", "Server Components"),
    ("How would you design a Type-ORM query to avoid N++1?", "leftJoinAndSelect"),
])
def test_design_questions(q, note):
    kind, rule = route(q)
    assert kind == "conceptual" and note in rule


def test_transition_and_code():
    q = "Nice upload recovery. Let's move to the next one. How do you manage a React WebSocket?"
    assert "IndexedDB" not in route(q)[1]
    assert route("Write a function to manage a WebSocket in JavaScript")[0] == "coding"
    assert route("Solve LeetCode 206 in Python")[0] == "coding"
    assert normalize_terms("const x = 'N++1 Type-ORM';") == "const x = 'N++1 Type-ORM';"
