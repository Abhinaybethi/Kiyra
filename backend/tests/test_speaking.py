from types import SimpleNamespace
import pytest
from practice.speaking import DRILLS, main
from realtime.backend_basics import backend_answer
from realtime.speaking import coach, plan


@pytest.mark.parametrize("q,seconds", [
    ("What is Node.js?", 30), ("Compare SQL and MongoDB", 45),
    ("Tell me about yourself", 45), ("Explain how promises work", 60),
    ("Tell me about a time you disagreed", 75), ("Design an upload service", 90),
    ("Briefly define a transaction", 15),
])
def test_pacing(q, seconds):
    assert plan(q).seconds == seconds


def test_preserve_explicit_modes_and_code():
    a = SimpleNamespace(requires_code=False, followup=True)
    assert plan("Another example?", followup=True).seconds == 20
    assert coach("x", "What is SQL?", "conceptual", a, "detailed") == "x"
    s = coach("Aim for 60-90 words. Ground facts.", "Define SQL", "conceptual", a, "auto")
    assert "60-90" not in s and "Ground facts" in s
    a.requires_code = True
    assert coach("code", "Write code", "coding", a, "auto") == "code"


def test_rehearsal(monkeypatch, capsys):
    assert all(backend_answer(q) for q, _ in DRILLS)
    answers = iter(["", "", "q"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    main()
    assert "req.params.id" in capsys.readouterr().out
