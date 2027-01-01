import httpx
import pytest
from unittest.mock import AsyncMock
from ai.provider import OllamaProvider, AIProviderError
from tools import core_check as tool


@pytest.fixture
def provider(monkeypatch):
    monkeypatch.setenv("KIYRA_CORE", "coder")
    return OllamaProvider(model="qwen2.5-coder:7b")


@pytest.mark.asyncio
@pytest.mark.parametrize("status,body,expected", [
    (200, '{"done":true}', "without answer tokens"),
    (200, '{"error":"runner stopped"}', "runner stopped"),
    (200, '{"message":{"content":"partial"}}\n{"error":"out of memory"}', "out of memory"),
    (200, '{"message":{"content":"partial"}}', "without completion marker"),
    (200, 'not json', "Malformed Ollama"),
    (404, '{"error":"model missing"}', "HTTP 404.*model missing"),
    (500, 'runner failed', "HTTP 500.*runner failed"),
])
async def test_failure_reaches_checker(monkeypatch, provider, status, body, expected):
    client = httpx.AsyncClient(transport=httpx.MockTransport(
        lambda req: httpx.Response(status, text=body)))
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: client)
    with pytest.raises(RuntimeError, match=expected):
        await tool.blind.generate(provider, tool.FRESH[0], True)
    assert client.is_closed


@pytest.mark.asyncio
@pytest.mark.parametrize("err", [httpx.ConnectError, httpx.ReadTimeout])
async def test_network_error(monkeypatch, provider, err):
    def fail(request):
        raise err("offline")
    client = httpx.AsyncClient(transport=httpx.MockTransport(fail))
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: client)
    with pytest.raises(RuntimeError, match="provider_unavailable.*Ollama"):
        await tool.blind.generate(provider, tool.FRESH[0], True)


@pytest.mark.asyncio
async def test_preflight(monkeypatch, provider, tmp_path):
    monkeypatch.setattr(tool.blind, "local_models", lambda: {})
    with pytest.raises(RuntimeError, match="Missing local model"):
        await tool.live(provider, tmp_path, True)
    monkeypatch.setattr(tool.blind, "local_models", lambda: {provider.model_name: "digest"})
    async def reply():
        yield "OK"
    complete = AsyncMock(side_effect=[AIProviderError("cold"), reply()])
    monkeypatch.setattr(provider, "complete", complete)
    mock = AsyncMock(return_value=0)
    monkeypatch.setattr(tool, "check", mock)
    assert await tool.live(provider, tmp_path, True) == 0
    assert complete.await_count == 2
    mock.assert_awaited_once_with(provider, tmp_path/"fresh.json", True)
