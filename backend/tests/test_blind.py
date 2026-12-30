import pytest
from tools import blind as b


def test_strict_grading(tmp_path,capsys):
    bank=b.cases()
    rows={f"{i}:{a}":dict(answer="answer",streamed="answer",warnings=[],first=1,finish="stop")
          for a in b.ARMS for i in range(1,101)}
    rows["1:bonsai/plain"]["finish"]="length"
    b.write(tmp_path/"results.json",rows)
    b.blind(tmp_path,bank,rows)
    with pytest.raises(ValueError,match="Unfinished"):
        b.score(tmp_path)
    packet=b.read(tmp_path/"review.json")
    key=b.read(tmp_path/"key.json")
    for item in packet:
        item.update(accurate=True,complete=True,no_invented_claims=True,met=[True]*len(item["checks"]))
        if key[item["id"]]=="qwen/kiyra" and item["id"].startswith("002"):
            item["met"][0]=False
    b.write(tmp_path/"review.json",packet)
    b.score(tmp_path)
    out=capsys.readouterr().out
    assert "bonsai/plain 99 /100" in out and "qwen/kiyra 99 /100" in out
    assert "bonsai/kiyra 100 /100" in out
    packet.pop()
    b.write(tmp_path/"review.json",packet)
    with pytest.raises(ValueError,match="duplicate"):
        b.score(tmp_path)


@pytest.mark.asyncio
async def test_blind_isolation():
    from test_interview_listening_mode import FakeProvider
    calls=[]
    class Capture(FakeProvider):
        async def complete(self,messages,**kwargs):
            calls.append(messages)
            return await super().complete(messages,**kwargs)
    for pipe in (True,False):
        result=await b.generate(Capture(),"Explain how a stream handles a slow reader",pipe)
        assert result["first"] is not None
        assert result["answer"]
        assert "slow reader" in str(calls[-1])
    assert len(calls)==2 and calls[0]!=calls[1]


@pytest.mark.asyncio
async def test_paired_run(tmp_path, monkeypatch):
    import io
    import ai.provider
    import llama_server
    from unittest.mock import Mock
    from test_interview_listening_mode import FakeProvider

    launcher = Mock()
    launcher.ensure.return_value = (True, "ready")
    monkeypatch.setattr(llama_server, "ModelServerLauncher", lambda **kw: launcher)
    monkeypatch.setattr(b, "local_models", lambda: {"qwen:test": "digest"})
    monkeypatch.setattr(b, "subprocess", Mock(check_output=Mock(return_value="revision")))
    monkeypatch.setattr(b, "urlopen", lambda *a, **kw: io.BytesIO(b'{"data":[{"id":"bonsai"}]}'))
    for cls in ("BonsaiProvider", "OllamaProvider"):
        monkeypatch.setattr(ai.provider, cls, lambda **kw: FakeProvider())
    await b.run(tmp_path, "qwen:test")
    launcher.stop.assert_called_once()
    rows = b.read(tmp_path/"results.json")
    assert len(rows) == 400
    assert all("FastAPI" in r["answer"] for r in rows.values())
    packet = b.read(tmp_path/"review.json")
    assert len(packet) == 400
    assert all("model" not in r and "arm" not in r for r in packet)
    with pytest.raises(ValueError, match="already prepared"):
        await b.run(tmp_path, "qwen:test")
