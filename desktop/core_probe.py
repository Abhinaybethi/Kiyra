"""Check the exact local model before starting a Core session."""
import json
import os
from urllib.request import Request, urlopen


def selected():
    return os.getenv("KIYRA_CORE", "").strip().lower()


def probe():
    model = {"coder": "qwen2.5-coder:7b", "4b": "qwen3.5:4b"}.get(selected())
    if not model:
        return False, "Set KIYRA_CORE to coder or 4b."
    payload = dict(model=model, messages=[dict(role="user", content="Reply OK")],
                   options=dict(num_predict=8, num_ctx=4096), stream=False)
    if selected() == "4b":
        payload["think"] = False
    request = Request("http://127.0.0.1:11434/api/chat", json.dumps(payload).encode(),
                      {"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=90) as response:
            data = json.load(response)
        if data.get("done") and data.get("message", {}).get("content", "").strip():
            return True, f"Ollama inference OK ({model})"
        return False, f"No usable output from {model}"
    except (ValueError, OSError) as exc:
        return False, f"Check ollama serve and ollama list for {model}: {exc}"


def verify_backend(api_url):
    try:
        with urlopen(api_url.rstrip("/") + "/health", timeout=8) as response:
            running = json.load(response).get("kiyra_core", "")
    except (ValueError, OSError) as exc:
        raise RuntimeError(f"Cannot verify backend: {exc}") from exc
    if running != selected():
        raise RuntimeError("Backend profile mismatch. Stop the previous backend and relaunch Kiyra.")
