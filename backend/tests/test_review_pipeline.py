import asyncio
import pytest
from ai.provider import AIProviderError
from realtime import review
from tools import blind, foundation, release_cases, model_pair


class Fake(foundation.Probe):
    model_name = "qwen2.5-coder:7b"

    def __init__(self, *answers):
        super().__init__()
        self.answers = iter(answers)

    async def complete(self, messages, **options):
        self.inputs.append(messages)
        async def tokens():
            yield next(self.answers)
        return tokens()


def test_references():
    assert "drain" in review.search("node stream backpressure")[0][1]
    assert not review.search("quantum gravity")
    assert review.plan("Explain queues and show an example")
    assert not review.plan("Explain queues")


def test_review_limit():
    async def run(fake):
        return [x async for x in review.reviewed(fake, [{"content":"system"}], {},
                lambda x: [] if x == "good" else ["bad"], {})]
    assert asyncio.run(run(Fake("good"))) == ["good"]
    assert asyncio.run(run(Fake("", "good"))) == ["good"]
    with pytest.raises(AIProviderError):
        asyncio.run(run(Fake("bad", "bad")))


def test_session_review(monkeypatch):
    monkeypatch.setenv("KIYRA_CORE","coder")
    monkeypatch.setenv("KIYRA_REVIEW","1")
    fake = Fake("Unfinished " + chr(96)*3, "A stack removes the most recently added item first.")
    row = asyncio.run(blind.generate(fake,"What is a stack in computer science?",True))
    assert len(fake.inputs) == 2
    assert "stack" in row["answer"] and "Unfinished" not in row["streamed"]


def test_release(monkeypatch):
    monkeypatch.setattr(model_pair, "RELEASE", True)
    assert len(model_pair.bank()) == 12
    assert release_cases.verify(1,"def solve(x):\n s=0\n for v in x:\n  if v>0: s+=v\n return s") == "pass"
    assert release_cases.verify(2,"def solve(x): return 0") == "fail"
    assert release_cases.verify(3,"def solve(x): return x[:1]+x[1:][::-1]") == "pass"
    assert release_cases.verify(4,"def solve(x): return __import__('os')") == "unchecked"
    assert release_cases.verify(5,"text") == "na"


def test_release_blind_scoring(monkeypatch,tmp_path,capsys):
    import io
    t = model_pair
    monkeypatch.setattr(t,"RELEASE",True)
    monkeypatch.setattr(t,"MODELS",("qwen3.5:4b","qwen2.5-coder:7b"))
    monkeypatch.setattr(t.b,"local_models",lambda: dict.fromkeys(t.MODELS,"mock"))
    monkeypatch.setattr(t,"post",lambda *a: io.BytesIO(b'{"done":true}'))
    answer = "def solve(x): return 0"
    monkeypatch.setattr(t,"generate",lambda *a: dict(answer=answer,streamed=answer,
                        first=.1,total=.2,warnings=[],finish="stop"))
    t.run(tmp_path)
    votes = t.b.read(tmp_path/"review.json")
    assert len(votes)==24
    for v in votes:
        assert "behavior" not in v and "model" not in v
        v.update(accurate=True,complete=True,no_invented_claims=True,met=[True]*len(v["checks"]))
    t.b.write(tmp_path/"votes.json",votes)
    t.score(tmp_path,tmp_path/"votes.json")
    assert capsys.readouterr().out.count("[12, 12, 4, 8]")==2
