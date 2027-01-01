"""Local paired evaluation. See evaluation/README.md."""
import argparse
import asyncio
import contextlib
import hashlib
import io
import json
from pathlib import Path
import random
import subprocess
import sys
from time import perf_counter
from unittest.mock import patch
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests"), str(ROOT.parent / "desktop")]
ARMS = ("bonsai/plain", "bonsai/kiyra", "qwen/plain", "qwen/kiyra")


def cases():
    rows = []
    for line in (ROOT / "evaluation/holdout.tsv").read_text(encoding="utf-8").splitlines():
        question, rubric = line.split("\t")
        rows.append((question, rubric.split("|")))
    if len(rows) != 100 or len({q for q, _ in rows}) != 100:
        raise ValueError("Expected 100 distinct questions")
    return rows


def write(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


async def generate(provider, question, pipeline):
    from test_interview_listening_mode import make_session, session_mod
    started = perf_counter()
    first = None
    metrics = {}
    warnings = []
    pieces = []
    if pipeline:
        session = make_session(provider=provider, listening=False)
        original = session.ws.send_text

        async def capture(raw):
            nonlocal first
            event = json.loads(raw)
            if event["type"] == "answer.streamed":
                delta = event["payload"].get("delta", "")
                pieces.append(delta)
                if first is None and delta.strip():
                    first = perf_counter() - started
            await original(raw)

        session.ws.send_text = capture

        async def empty(*args, **kwargs):
            return "", "isolated", "", None

        # One fresh session per turn. Never query a real profile or remote GitHub.
        with patch.object(session, "_live_context", empty), patch.object(
                session_mod, "retrieve_context_sync", return_value=("", {})):
            await session._handle_text_message(json.dumps({"type": "generate_answer",
                "payload": {"question": question, "source": "manual"}}))
            await session._answer_task
        events = [e["payload"] for e in session.ws.sent if e["type"] == "answer.generated"]
        if len(events) != 1:
            errors = [e["payload"] for e in session.ws.sent if e["type"] == "session.error"]
            if errors:
                error = errors[-1]
                raise RuntimeError(f"{error.get('code')}: {error.get('message')}")
            raise RuntimeError(f"Expected one completed answer from Kiyra, received {len(events)}")
        data = events[0]
        answer = data["answer"]
        metrics = data.get("generation_metrics") or {}
        warnings = data.get("quality_warnings") or []
    else:
        stream = await provider.complete([
            {"role": "system", "content": "Answer this interview question accurately and completely. Be concise."},
            {"role": "user", "content": question}], stream=True, temperature=0.2,
            max_tokens=512, stream_metrics=metrics)
        async for delta in stream:
            if first is None and delta.strip():
                first = perf_counter() - started
            pieces.append(delta)
        answer = "".join(pieces)
    finish = metrics.get("finish_reason") or getattr(provider, "last_done_reason", None)
    return dict(answer=answer, streamed="".join(pieces), first=first, total=perf_counter()-started,
                finish=finish, warnings=warnings)


def blocked(row):
    return (not row["answer"].strip() or row["finish"] in ("length", "max_tokens") or row["answer"].count("```") % 2 != 0 or
            any(x in row["warnings"] for x in ("Output limit reached", "Unfinished code block", "SQL schema mismatch")))


def blind(folder, bank, results):
    packet, key = [], {}
    rng = random.SystemRandom()
    for n, (q, checks) in enumerate(bank, 1):
        arms = list(ARMS)
        rng.shuffle(arms)
        for letter, arm in zip("ABCD", arms):
            code = f"{n:03}{letter}"
            row = results[f"{n}:{arm}"]
            key[code] = arm
            packet.append(dict(id=code, question=q, answer=row["answer"], streamed=row["streamed"],
                               checks=checks, met=[None]*len(checks), accurate=None,
                               complete=None, no_invented_claims=None, note=""))
    write(folder / "key.json", key)
    write(folder / "review.json", packet)


def score(folder):
    key, results = read(folder/"key.json"), read(folder/"results.json")
    reviews = read(folder/"review.json")
    bank = cases()
    if len(reviews) != 400 or {r["id"] for r in reviews} != {f"{i:03}{c}" for i in range(1,101) for c in "ABCD"}:
        raise ValueError("Missing or duplicate reviews")
    scores = {arm: {} for arm in ARMS}
    for item in reviews:
        code = item["id"]
        arm, n = key[code], int(code[:3])
        row = results[f"{n}:{arm}"]
        q, checks = bank[n-1]
        if (item["question"],item["checks"],item["answer"],item["streamed"]) != (q,checks,row["answer"],row["streamed"]):
            raise ValueError(f"Review content changed at {code}")
        votes = [*item["met"], item["accurate"], item["complete"], item["no_invented_claims"]]
        if len(votes) != len(checks)+3 or any(type(v) is not bool for v in votes):
            raise ValueError(f"Unfinished review at {code}. Every decision must be true or false.")
        scores[arm][n] = all(votes) and not blocked(row)
    for arm, rows in scores.items():
        if len(rows) != 100:
            raise ValueError("Invalid key")
        times = [results[f"{n}:{arm}"]["first"] for n in rows]
        fast = sum(t is not None and t <= 1.5 for t in times)
        print(arm, sum(rows.values()), "/100 fully correct,", fast, "within 1.5s. Missed",
              sorted(n for n, ok in rows.items() if not ok))
    for model in ("bonsai", "qwen"):
        a,b = scores[model+"/plain"], scores[model+"/kiyra"]
        print(model, "pipeline gains", sorted(n for n in a if b[n] and not a[n]),
              "losses", sorted(n for n in a if a[n] and not b[n]))


def local_models():
    with urlopen("http://127.0.0.1:11434/api/tags",timeout=5) as response:
        return {m["name"]:m["digest"] for m in json.load(response)["models"]}


async def run(folder, qwen):
    from ai.provider import BonsaiProvider, OllamaProvider
    from llama_server import ModelServerLauncher
    bank = cases()
    if not qwen.lower().startswith("qwen") or "cloud" in qwen.lower() or qwen not in local_models():
        raise ValueError("Choose an installed local Qwen tag from ollama list")
    folder.mkdir(parents=True,exist_ok=True)
    if (folder/"review.json").exists():
        raise ValueError("Review already prepared. Use score or a new folder.")
    launcher = ModelServerLauncher(host="127.0.0.1",port=8080)
    meta = dict(bank=hashlib.sha256(json.dumps(bank).encode()).hexdigest(),
                qwen=qwen, digest=local_models()[qwen],
                commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip())
    if (folder/"manifest.json").exists() and read(folder/"manifest.json") != meta:
        raise ValueError("Changed build, model or questions. Use a fresh output directory.")
    write(folder/"manifest.json",meta)
    path = folder/"results.json"
    results = read(path) if path.exists() else {}
    for model in ("bonsai","qwen"):
        if all(f"{i}:{model}/{kind}" in results for i in range(1,101) for kind in ("plain","kiyra")):
            continue
        provider = None
        try:
            if model == "bonsai":
                ok, detail = launcher.ensure()
                print(detail)
                if not ok:
                    raise RuntimeError(detail)
                with urlopen(launcher.models_url(),timeout=5) as response:
                    name = json.load(response)["data"][0]["id"]
                if "bonsai" not in name.lower():
                    raise ValueError(f"Expected Bonsai, found {name}")
                provider = BonsaiProvider(base_url="http://127.0.0.1:8080/v1",model=name)
            else:
                provider = OllamaProvider(base_url="http://127.0.0.1:11434",model=qwen)
            await provider.complete([{"role":"user","content":"Reply OK"}],max_tokens=12)
            for i,(q,_) in enumerate(bank,1):
                for pipeline in (bool(i%2), not bool(i%2)):
                    label = f"{i}:{model}/" + ("kiyra" if pipeline else "plain")
                    if label in results:
                        continue
                    print(label,flush=True)
                    with contextlib.redirect_stdout(io.StringIO()):
                        row = await asyncio.wait_for(generate(provider,q,pipeline),120)
                    if not row["answer"].strip():
                        raise RuntimeError(f"Empty answer at {label}. Restart to retry.")
                    results[label] = row
                    write(path,results)
        finally:
            if provider and hasattr(provider,"aclose"):
                await provider.aclose()
            if model == "bonsai":
                launcher.stop()
    blind(folder,bank,results)
    print("Send only the blinded file for review",folder/"review.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["run","score"])
    parser.add_argument("--out",type=Path,default=Path.home()/"KiyraBlind")
    parser.add_argument("--qwen",default="qwen3.5:4b")
    args = parser.parse_args()
    if args.action == "score":
        score(args.out)
    else:
        asyncio.run(run(args.out,args.qwen))
