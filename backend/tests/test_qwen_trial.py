from types import SimpleNamespace
from unittest.mock import Mock
import pytest

from tools import qwen_trial as t
from realtime import qwen_candidate as candidate


def test_guards():
    provider = SimpleNamespace(provider_label="ollama",model_name=t.MODEL)
    analysis = SimpleNamespace(project_related=False)
    resolution = SimpleNamespace(followup=False)
    def enabled(mode="auto"):
        return candidate.eligible(provider,"Explain iterator exhaustion",analysis,resolution,"conceptual",mode)
    assert enabled() and not enabled("short")
    resolution.followup=True
    assert not enabled()
    resolution.followup=False
    analysis.project_related=True
    assert not enabled()
    analysis.project_related=False
    provider.model_name="other"
    assert not enabled()


@pytest.mark.asyncio
async def test_fresh_trial(tmp_path,monkeypatch,capsys):
    from test_interview_listening_mode import FakeProvider
    import ai.provider
    from config import settings
    monkeypatch.setattr(settings,"answer_mode","auto")
    calls=[]
    class Fake(FakeProvider):
        model_name=t.MODEL
        provider_label="ollama"
        async def complete(self,messages,**kw):
            if kw.get("stream"):
                calls.append((messages,kw))
            return await super().complete(messages,**kw)
    monkeypatch.setattr(t,"subprocess",Mock(check_output=Mock(return_value="v2")))
    monkeypatch.setattr(t.b,"local_models",lambda:{t.MODEL:"test"})
    monkeypatch.setattr(ai.provider,"OllamaProvider",lambda **kw:Fake())
    await t.run(tmp_path)
    assert len(calls)==48
    compact=[m[1]["content"] for m,k in calls if m[0]["content"].startswith("Answer the exact")]
    assert compact==[q for q,_ in t.bank()], [(n,q[:40]) for n,(q,_) in enumerate(t.bank(),1) if q not in compact]
    assert all(k["max_tokens"]==512 and k["temperature"]==0.2 for m,k in calls)
    path=tmp_path/"review.json"
    with pytest.raises(ValueError,match="Unreviewed"):
        t.score(tmp_path,path)
    packet=t.b.read(path)
    assert len(packet)==48
    for row in packet:
        row.update(met=[True]*len(row["checks"]),accurate=True,complete=True,no_invented_claims=True)
    packet[0]["met"][0]=False
    t.b.write(path,packet)
    t.score(tmp_path,path)
    out=capsys.readouterr().out
    assert "23 / 24" in out and "24 / 24" in out
    packet[1]["answer"]="modified"
    t.b.write(path,packet)
    with pytest.raises(ValueError,match="Changed"):
        t.score(tmp_path,path)


@pytest.mark.asyncio
async def test_regression_route(monkeypatch):
    from test_interview_listening_mode import FakeProvider
    from config import settings
    monkeypatch.setattr(settings,"answer_mode","auto")
    prompts=[]
    class Check(FakeProvider):
        model_name=t.MODEL
        provider_label="ollama"
        async def complete(self,messages,**kw):
            prompts.append(messages[0]["content"])
            return await super().complete(messages,**kw)
    for q,_ in t.bank(True):
        result=await t.b.generate(Check(),q,True)
        assert result["answer"]
    assert len(prompts)==100
    print("Compact routes",sum(p.startswith("Answer the exact") for p in prompts))
