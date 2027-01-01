import asyncio
import os
from unittest.mock import patch

import pytest
from tools import core_check, foundation, blind
from realtime import verification as v, core, qwen_candidate


@pytest.mark.parametrize("support", ["9", "some", "no", "0"])
def test_support(support):
    question = f"Find recall and precision if a model predicts only negatives and the data has {support} actual positives."
    text = v.binary_metrics(question)
    assert "Precision is undefined" in text
    assert ("Recall is 0" in text) == (support in {"9", "some"})


def test_ambiguous():
    for suffix in ["", " and explain F1", " but the dataset has no labels"]:
        assert v.binary_metrics("Explain precision and recall when a classifier never predicts positive" + suffix) is None
    assert v.binary_metrics(core_check.QUESTIONS[6] + " Give a plot.") is None


def test_js():
    broken = "useEffect(() => { return () => { feed.close(); }; const feed = connect(id); }, [id]);"
    assert v.js_checks(broken)
    assert not v.js_checks("useEffect(() => {const feed=connect(id);return () => feed.close();}, [id]);")
    assert v.js_checks("const {Model} = require('sequelize'); new Sequelize(url)")
    assert not v.js_checks("const {Model, Sequelize} = require('sequelize'); new Sequelize(url)")


def test_python():
    def issues(body):
        return v.check("Write Python", "```python\n" + body + "\n```")
    assert issues("def f():\n    return 1\n    print(2)")
    assert issues("def f(:")
    assert issues("q = deque()")
    assert not issues("from collections import deque\nq = deque()")


def test_evidence():
    assert v.check("Sequelize one-to-one", "Use hasOne")
    assert not v.check("Sequelize one-to-one", "Use a unique foreign key")
    assert v.check("Node writable backpressure", "Wait")
    assert not v.check("Node writable backpressure", "Already accepted. Wait for drain.")
    assert v.check("Express streaming", "send an appropriate error response")


def test_session_bypass():
    with patch.dict(os.environ, KIYRA_CORE="coder", ANSWER_MODE="auto"):
        provider = foundation.Probe()
        provider.model_name = core.MODELS["coder"]
        row = asyncio.run(blind.generate(provider, core_check.QUESTIONS[6], True))
        assert not provider.inputs
        assert "Recall is 0" in row["answer"] == row["streamed"]
        assert qwen_candidate.exact(core_check.FRESH[-1]) == "12"
        assert not set(core_check.FRESH).intersection(foundation.questions() + list(core_check.QUESTIONS))
