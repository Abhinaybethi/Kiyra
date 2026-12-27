from types import SimpleNamespace
from realtime.interview_turn import focus, personal, task_prompt


def test_switch_preserves_all_parts():
    q = focus("Great answer about React. Next question. What is Node? JS and why use it? Give an example.")
    assert q == "What is Node.js and why use it? Give an example."
    assert focus("What are root parameters and query parameters?").startswith("What are route")
    assert focus("How does a sync, a weight work?") == "How does async/await work?"
    assert focus("Next question. What is has one and belongs to in SQLEs?") == "What is hasOne and belongsTo in Sequelize?"


def test_scope_and_constraints():
    a = SimpleNamespace(requires_code=False)
    assert personal("Did you actually build an evaluation set?")
    rules, _ = task_prompt("", "", "Describe a non-AI problem you solved.", a)
    assert "Exclude AI" in rules
    rules, _ = task_prompt("", "", "What should I trace for silent agent failures?", a)
    assert "empty answers" in rules
    assert task_prompt("a", "b", "What is SQL?", a) == ("a", "b")


def test_usage_check_before_display():
    import asyncio
    from realtime.interview_turn import check_usage

    async def tokens():
        for token in ("Local demo. It has thou", "sands of users. ", "The pilot had 12 users."):
            yield token

    async def run():
        return "".join([t async for t in check_usage(tokens(), "How many users?", "Pilot: 12 users")])

    text = asyncio.run(run())
    assert "thousands" not in text and "12 users" in text and "do not verify" in text


def test_explicit_code_is_preserved():
    from realtime.interview_turn import route_experience
    a = SimpleNamespace(requires_code=True, intent="coding")
    route_experience("Describe a non-AI issue and show me the code.", a)
    assert a.requires_code and a.intent == "coding"
    route_experience("Did you actually build a regression suite?", a)
    assert not a.requires_code and a.intent == "behavioral"


def test_unseen_scenario_and_context_guards():
    from realtime.interview_turn import technical_request
    a = SimpleNamespace(requires_code=False, project_related=False, intent="general")
    r = SimpleNamespace(followup=False, referent="queue")
    q = "Why can queue retries produce duplicates? How would you verify a fix?"
    def build(question):
        return technical_request("", "old context", 320, question=question,
                                 analysis=a, resolution=r, qtype="conceptual")
    system, user, _ = build(q)
    assert q in user and "old context" not in user
    assert "verify" in system and "false premises" in system
    assert build("How did you handle retries?")[1] == "old context"
    r.followup = True
    assert build("How does it work?")[1] == "old context"


def test_unrelated_comparison_skips_model_evaluation():
    a = SimpleNamespace(requires_code=False)
    system, _ = task_prompt("", "", "How does comparison work in Python?", a)
    assert "held-out" not in system
