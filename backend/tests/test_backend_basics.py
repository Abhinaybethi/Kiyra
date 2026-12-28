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
