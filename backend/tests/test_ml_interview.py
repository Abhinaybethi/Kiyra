from types import SimpleNamespace
import pytest
from realtime.interview_turn import focus
from realtime.ml_interview import classify, apply_kind, prepare, closing


@pytest.mark.parametrize("question, expected", [
    ("How would you evaluate a classifier when the positive class is rare?", "threshold"),
    ("Suppose a SQL query has more rows than expected after a join.", "grain"),
    ("Imagine a model fails in the cloud after a change. How would you make it reproducible?", "Git SHA"),
])
def test_scenario(question, expected):
    plan = classify(question)
    a = SimpleNamespace(requires_code=True, project_related=True)
    assert apply_kind(plan, a, "coding") == "conceptual"
    assert not a.requires_code and not a.project_related
    system, user, natural = prepare(plan, question, "Cashfree", "", SimpleNamespace(followup=False))
    assert expected in system and natural and user == question


@pytest.mark.parametrize("q", [
    "Describe a data set you prepared.",
    "Choose a machine learning library you have used.",
    "What is your educational background?",
    "Tell me about a time your result did not make sense.",
    "Describe a code review when you disagreed with feedback.",
])
def test_unsupported_experience(q):
    plan = classify(q)
    assert plan[0] == "behavioral"
    system, user, _ = prepare(plan, q, "Cashfree payments", "", None)
    assert "No verified example" in user and "hypothetical" in system


def test_source_filter_and_task_boundary():
    q = focus("Good. Here is the next question. What ML project have you worked on?")
    assert q.startswith("What ML")
    _, user, _ = prepare(classify(q), q, "Whisper transcribes audio. Cashfree handles payments.", "", None)
    assert "Whisper" in user and "Cashfree" not in user
    assert not classify("Write a SQL query to find duplicate rows after a join.")
    assert closing("Goodbye!") and not closing("Goodbye. One last question?")
