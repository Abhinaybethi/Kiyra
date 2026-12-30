import pytest
from realtime.backend_basics import backend_answer
from realtime.interview_turn import focus


@pytest.mark.parametrize("q, expected", [
    ("What is the difference between GED? Post, put. Patch. and Delete.", "GET reads"),
    ("What is the difference between REC, Perans? REC! Query. and React. Body.", "req.params.id"),
    ("What are the different types of associations and sequilies? Explain them.", "belongsToMany"),
    ("What are primary keys? Foreign keys. EnSQLJoyns, Explain their purpose.", "LEFT JOIN"),
    ("What is error-handling middleware in Express.js?", "(err, req, res, next)"),
    ("What is the difference between hasOne() and belongsTo() in Sequelize?", "Profile.userId"),
    ("What is asynchronous programming in JavaScript? ExplainPromises and Async, await.", "rejection"),
])
def test_direct_answer(q, expected):
    assert expected in backend_answer(focus(q))


def test_preserve_extra_requirements():
    assert not backend_answer(focus("What is middleware in Express.js? Write code for JWT validation."))
    assert focus("Explain GED certification") == "Explain GED certification"
    assert focus("React Body") == "React Body"
    assert not backend_answer("How did you use Sequelize in your project?")


@pytest.mark.parametrize("question, expected", [
    ("Next question. What is the difference between hasOne? and belongs to, InSQLize.", "Profile.userId"),
    ("Compare has one and belongs to in Sequelize", "unique constraint"),
    ("What are the three states of a promise? How does a sync await work with promises?", "try/catch"),
    ("Compare PUT and PATCH", "incrementing"),
    ("What is routing in Express? JS. and how does it work?", "req.params.id"),
    ("Compare root parameters and query parameters in Express, JS", "req.query.page"),
    ("How does middleware execution work in Express.js and how can you use it for authentication and request validation?", "separate validator"),
    ("Compare inner join and left join and SQL", "Ravi"),
])
def test_spoken_backend(question, expected):
    assert expected in backend_answer(focus(question))


def test_new_question_or_specific_request():
    from realtime.backend_basics import spoken_guidance
    q = "How do Sequelize associations handle a nullable foreign key?"
    assert not backend_answer(q)
    assert "Profile.userId" in spoken_guidance(q, "conceptual", False)
    assert not spoken_guidance(q, "coding", True)
    assert not backend_answer("Compare PUT and PATCH and write a working API")
    assert not backend_answer("What is Sequelize? Explain transactions too.")


@pytest.mark.asyncio
@pytest.mark.parametrize("event", ["generate_answer", "turn.send"])
async def test_selected_project_keeps_backend_examples_and_closing(monkeypatch, event):
    import asyncio
    import json
    from test_interview_listening_mode import make_session, session_mod

    monkeypatch.setattr(session_mod, "retrieve_context_sync", lambda *a, **kw: ("", {}))
    session = make_session()
    session._portfolio = ("expense",)
    for question, expected in [
        ("What is Sequelize?", "User.findByPk"),
        ("Next question. Compare has one and belongs to in SQLize.", "Profile.userId"),
        ("We have come to the end of this interview. Goodbye.", "Thank you"),
    ]:
        await session._handle_text_message(json.dumps({
            "type": event, "payload": {"text": question, "question": question, "source": "manual"}
        }))
        await asyncio.wait_for(session._answer_task, 5)
        answers = [e["payload"]["answer"] for e in session.ws.sent if e["type"] == "answer.generated"]
        assert expected in answers[-1]


@pytest.mark.parametrize("q,terms", [
    ("Let's dig a little deeper. What is middleware in Express? JS", ["next()", "401"]),
    ("Compare GET? Post, PUD. Page. and Delete.", ["PUT /expenses", "PATCH /expenses", "DELETE"]),
    ("How do GET, POST, PUT, Page and DELETE differ?", ["PATCH", "idempotent"]),
    ("Explain React? forAmS, React. Query, and React. Body.", ["req.params.id", "req.query.notify", "req.body.amount"]),
    ("How do request parameters, rec query and req body differ in Express?", ["req.params.id", "req.query.notify"]),
    ("What are the types of relationships in SQL?", ["unique foreign key", "junction table"]),
])
def test_backend_speech_variants(q, terms):
    answer = backend_answer(focus(q))
    assert all(t in answer for t in terms)


def test_no_overcorrection():
    from realtime.ml_interview import closing
    for q in ("Compare React Query and Redux", "What is a page in SQL?", "Explain React forms"):
        assert focus(q) == q
        assert not backend_answer(q)
    q = focus("Compare GET, POST, PUD, Page and DELETE. Write code to handle them.")
    assert "PATCH" in q and not backend_answer(q)
    end = "We have come to the end of this interview. Thank you for taking the time to join this interview."
    assert closing(end)
    assert not closing(end + " What would you change?")
