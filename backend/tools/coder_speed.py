"""Local warm decode comparison. Close Kiyra first. No saved settings changed."""
import json
from pathlib import Path
from statistics import median
from time import perf_counter
from urllib.request import Request, urlopen

MODEL = "qwen2.5-coder:7b"
API = "http://127.0.0.1:11434/api/"
CASES = {
    "legacy": {"num_batch": 2048, "num_ubatch": 2048},
    "default": {},
    "small": {"num_batch": 256},
}
PROMPTS = (
    "Explain the lifecycle of an HTTP request through a reverse proxy in 150 words.",
    "Explain how to measure and improve database query latency in 150 words.",
)


def placement():
    with urlopen(API + "ps", timeout=5) as response:
        for m in json.load(response)["models"]:
            if m.get("name") == MODEL or m.get("model") == MODEL:
                return {key: m.get(key) for key in ("size", "size_vram", "context_length", "digest")}
    return {}


def measure(case, prompt, limit=96):
    opts = dict(num_ctx=4096, num_predict=limit, temperature=0, seed=42, **CASES[case])
    body = dict(model=MODEL, options=opts, messages=[dict(role="user", content=prompt)], stream=True)
    req = Request(API+"chat", json.dumps(body).encode(), {"Content-Type":"application/json"})
    start = perf_counter()
    first = None
    with urlopen(req, timeout=150) as response:
        for line in response:
            if not line.strip():
                continue
            event = json.loads(line)
            if event.get("error"):
                raise RuntimeError(event["error"])
            if first is None and event.get("message", {}).get("content", "").strip():
                first = perf_counter()-start
            if event.get("done"):
                total = perf_counter()-start
                count = event.get("eval_count") or 0
                duration = event.get("eval_duration") or 0
                if not count or not duration or first is None:
                    raise RuntimeError("Missing token timing or empty answer")
                return dict(case=case, first=first, total=total, tokens=count,
                            tokens_s=count*1e9/duration, load_s=(event.get("load_duration") or 0)/1e9,
                            prefill_s=(event.get("prompt_eval_duration") or 0)/1e9,
                            placement=placement())
    raise RuntimeError("Ollama stream ended early")


def run(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for case in CASES:
        print("Warming", case, flush=True)
        measure(case, "Reply OK", 8)
        for i, prompt in enumerate(PROMPTS):
            row = measure(case, prompt)
            row["prompt_index"] = i
            rows.append(row)
            path.write_text(json.dumps(rows, indent=2), encoding="utf8")
            p = row["placement"]
            share = (f"{100*p['size_vram']/p['size']:.1f}%"
                     if p.get("size") and p.get("size_vram") is not None else "unknown")
            print(f"{case} {i+1}: GPU memory share {share}, {row['tokens_s']:.1f} tokens/s, "
                  f"first {row['first']:.2f}s, total {row['total']:.2f}s, tokens {row['tokens']}", flush=True)
    for case in CASES:
        group = [r for r in rows if r["case"] == case]
        print(case, "median tokens/s", round(median(r["tokens_s"] for r in group), 2))
    print("Saved", path)


if __name__ == "__main__":
    try:
        run(Path.home()/"KiyraFoundation"/"coder"/"speed.json")
    except (OSError, ValueError, RuntimeError) as exc:
        raise SystemExit(f"Speed check incomplete. Check local Ollama and {MODEL}. {exc}")
