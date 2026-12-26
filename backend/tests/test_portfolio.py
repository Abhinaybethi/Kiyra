from types import SimpleNamespace
from realtime.portfolio import evidence, selected, PROJECTS

ALL = list(PROJECTS)


def test_scope():
    assert selected(["unknown", "chat", "chat"]) == ("chat",)
    assert not evidence([], "Explain Cove")
    assert not evidence(["chat"], "Explain Expense Tracker")
    assert not evidence(ALL, "What is Express middleware?")
    assert not evidence(ALL, "Can you join on Friday?")
    assert "SQLite" in evidence(ALL, "Explain group chat")
    assert "MySQL" not in evidence(ALL, "Explain group chat")
    assert "Cashfree" in evidence(ALL, "Explain Expense Tracker")
    assert "Kokoro" in evidence(ALL, "Explain F.R.I.D.A.Y.")
    assert "FFmpeg" in evidence(ALL, "Explain Clips-Cuts")
    assert "WASAPI" in evidence(ALL, "Explain Kiyra")


def test_followup_switch_and_ambiguity():
    history = [SimpleNamespace(question="Explain Expense Tracker", followup=False)]
    answer = evidence(ALL, "How did you handle payments?", history)
    assert "Cashfree" in answer and "SQLite" not in answer
    assert "Cashfree" not in evidence(ALL, "Explain Cove", history, True)
    assert not evidence(ALL, "Define middleware", history)
    assert "Ask which" in evidence(ALL, "Explain your project")
    assert "Cove" in evidence(ALL, "Tell me about your projects")
