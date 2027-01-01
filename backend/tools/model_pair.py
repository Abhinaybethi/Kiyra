"""Paired model-only pilot, independent of Kiyra's runtime routing."""
import argparse
import hashlib
import json
import random
import statistics
import sys
from pathlib import Path
from time import perf_counter
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import blind as b
from tools.qwen_trial import packet, bank as previous

MODELS = ("qwen3.5:4b", "qwen3.5:9b")
SYSTEM = "Answer this interview question accurately and completely. Be concise."
OPTIONS = dict(temperature=0.2, seed=42, num_ctx=4096, num_predict=512)


RELEASE = False


def bank():
    if RELEASE:
        from tools.release_cases import bank as release_bank
        return release_bank()
    if MODELS[1] == "qwen2.5-coder:7b":
        lines = (b.ROOT/"evaluation/v6.tsv").read_text(encoding="utf8").splitlines()
        if len(lines) != 100:
            raise ValueError("Expected the V6 regression bank")
        return [(q, rubric.split("|")) for q, rubric in
                (line.split("\t") for line in lines[:90])]
    rows = []
    seen = {q.casefold() for q, _ in previous() + b.cases()}
    for line in (b.ROOT/"evaluation/model_pair.tsv").read_text(encoding="utf8").splitlines():
        q, rubric = line.split("\t")
        if not q or q.casefold() in seen or not all(rubric.split("|")):
            raise ValueError("Duplicate or empty question/check")
        seen.add(q.casefold())
        rows.append((q, rubric.split("|")))
    if len(rows) != 24:
        raise ValueError("Expected 24 pairs")
    return rows


def post(endpoint, payload):
    req = Request("http://127.0.0.1:11434/api/"+endpoint,
                  json.dumps(payload).encode(), {"Content-Type":"application/json"})
    return urlopen(req, timeout=180)


def generate(model, question):
    payload = dict(model=model, options=OPTIONS, stream=True,
                   messages=[dict(role="system", content=SYSTEM), dict(role="user", content=question)])
    if model.startswith("qwen3"):
        payload["think"] = False
    started = perf_counter()
    first, pieces = None, []
    with post("chat", payload) as response:
        for line in response:
            if not line.strip():
                continue
            event = json.loads(line)
            if event.get("error"):
                raise RuntimeError(event["error"])
            delta = event.get("message", {}).get("content", "")
            if first is None and delta.strip():
                first = perf_counter()-started
            pieces.append(delta)
            if event.get("done"):
                if first is None:
                    raise RuntimeError("Empty answer")
                answer = "".join(pieces)
                return dict(answer=answer, streamed=answer, first=first,
                            total=perf_counter()-started, finish=event.get("done_reason"),
                            tokens=event.get("eval_count"), warnings=[])
    raise RuntimeError("Interrupted model stream. Resume with the same command.")


def run(folder):
    rows = bank()
    tags = b.local_models()
    missing = set(MODELS)-tags.keys()
    if missing:
        raise ValueError(f"Missing local models {sorted(missing)}")
    folder.mkdir(exist_ok=True, parents=True)
    if (folder/"review.json").exists():
        raise ValueError("Completed trial. Use score or a fresh --out directory.")
    meta = dict(models={m:tags[m] for m in MODELS}, options=OPTIONS, system=SYSTEM,
                bank=hashlib.sha256(json.dumps(rows).encode()).hexdigest())
    manifest = folder/"manifest.json"
    if manifest.exists() and b.read(manifest) != meta:
        raise ValueError("Trial changed. Select a new --out folder.")
    b.write(manifest, meta)
    path = folder/"results.json"
    results = b.read(path) if path.exists() else {}
    for model in MODELS:
        pending = [(f"{n}:{model}", q) for n,(q,_) in enumerate(rows,1)
                   if f"{n}:{model}" not in results]
        if not pending:
            continue
        print("Warming", model, flush=True)
        generate(model, "Reply OK")
        for label, q in pending:
            print(label, flush=True)
            results[label] = generate(model, q)
            if RELEASE:
                from tools.release_cases import verify
                results[label]["behavior"] = verify(int(label.split(":")[0]), results[label]["answer"])
            b.write(path, results)
        # Free VRAM before loading the next model. Run on a dedicated local server.
        with post("generate", dict(model=model, keep_alive=0, stream=False)) as response:
            if not json.load(response).get("done"):
                raise RuntimeError("Model unload failed")
    key = {}
    for n in range(1,len(rows)+1):
        for letter,model in zip("AB",random.SystemRandom().sample(MODELS,2)):
            key[f"{n:03}{letter}"] = model
    b.write(folder/"key.json",key)
    b.write(folder/"review.json",list(packet(rows,results,key)))
    print("Share only",folder/"review.json")


def score(folder, review):
    rows = bank()
    key = b.read(folder/"key.json")
    results = b.read(folder/"results.json")
    votes = b.read(review)
    stats = {m:[] for m in MODELS}
    for n in range(1,len(rows)+1):
        if {key[f"{n:03}{c}"] for c in "AB"} != set(MODELS):
            raise ValueError("Invalid model pairing")
    for item, ref in zip(votes, packet(rows,results,key), strict=True):
        code = ref["id"]
        n = int(code[:3])
        model = key[code]
        row = results[f"{n}:{model}"]
        if any(item[k]!=ref[k] for k in ("id","question","answer","streamed","checks")):
            raise ValueError(f"Packet mismatch at {code}")
        flags = [item[k] for k in ("accurate","complete","no_invented_claims")]
        if len(item["met"])!=len(ref["checks"]) or any(type(v)!=bool for v in flags+item["met"]):
            raise ValueError(f"Unfinished review at {code}")
        factual = flags[0] and flags[2]
        complete = flags[1] and all(item["met"])
        cutoff = b.blocked(row) or row["finish"]!="stop"
        if not (factual and complete) and not item["note"].strip():
            raise ValueError(f"Explain rejection at {code}")
        if RELEASE and n <= 4:
            cutoff = cutoff or row.get("behavior") != "pass"
        stats[model].append((factual,complete,cutoff,factual and complete and not cutoff))
    passed = {}
    for m, scores in stats.items():
        counts = [sum(col) for col in zip(*scores)]
        passed[m] = {i for i,s in enumerate(scores,1) if s[-1]}
        timings = [results[f"{n}:{m}"] for n in range(1,len(rows)+1)]
        if RELEASE:
            print(m, "Python checks", [r.get("behavior","unchecked") for r in timings[:4]])
        print(m, "out of", len(rows), "factual, complete, output flags, strict", counts)
        print("First within 1.5s", sum(r["first"]<=1.5 for r in timings),
              "median first / total seconds",
              *(round(statistics.median(r[k] for r in timings),2) for k in ("first","total")))
    a,c = MODELS
    print(a, "only",sorted(passed[a]-passed[c]),c,"only",sorted(passed[c]-passed[a]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["run","score"])
    parser.add_argument("--out",type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--release",action="store_true")
    group.add_argument("--coder",action="store_true",help="Compare 4B with Coder 7B on 90 technical prompts")
    parser.add_argument("--review",type=Path)
    args = parser.parse_args()
    RELEASE = args.release
    if RELEASE:
        args.out = args.out or Path.home()/"KiyraRelease"
    if args.coder or RELEASE:
        MODELS = (MODELS[0], "qwen2.5-coder:7b")
    args.out = args.out or Path.home()/("KiyraCoderPair" if args.coder else "KiyraModelPair")
    try:
        if args.action=="run":
            run(args.out)
        else:
            score(args.out,args.review or args.out/"review.json")
    except (ValueError,RuntimeError,OSError) as exc:
        raise SystemExit(f"{exc}. Check files and local Ollama on port 11434.") from exc
