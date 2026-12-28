from types import SimpleNamespace
import pytest
from realtime.ml_speech import spoken_ml, short_example
from realtime.question_analyzer import analyze_question
from realtime.prompts import answer_type


def run(q, previous=""):
    a = analyze_question(q)
    r = SimpleNamespace(followup=bool(previous), resolved_question=previous)
    return spoken_ml("Use the headings Definition", "context", q, a, answer_type(q, a), r)


@pytest.mark.parametrize("q, phrase", [
    ("How does machine learning work?", "training from inference"),
    ("How would you evaluate a RAG system?", "unseen examples"),
    ("Compare supervised learning and unsupervised learning", "same task"),
])
def test_ml_prose(q, phrase):
    system, _, enabled = run(q)
    assert enabled and phrase in system and "Use the headings" not in system


def test_followup_and_guards():
    system, user, enabled = run("Why?", "Why does overfitting happen?")
    assert enabled and "same example" in system and user == "context"
    assert not run("Write a Python function for linear regression")[2]
    assert not run("What is Express middleware?")[2]
    assert not run("Compare AI and ML in a table")[2]


def test_examples():
    assert "50%" in short_example("What is the difference between precision and recall?")
    assert "sender" in short_example("What is overfitting?")
    assert not short_example("Explain RAG in my own project")
