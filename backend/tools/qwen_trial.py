"""Run a new, independent Qwen-only comparison. Never overwrite the original trial."""
import argparse
from unittest.mock import patch
import asyncio
import contextlib
import hashlib
import io
import json
from pathlib import Path
import random
import os
import statistics
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import blind as b

MODEL = "qwen3.5:4b"


def arms():
    if os.getenv("KIYRA_V6") == "1":
        return ("v5", "v6")
    return ("v4", "v5") if os.getenv("KIYRA_V5") == "1" else ("plain", "kiyra")


def bank(replay=False):
    if os.getenv("KIYRA_V4") == "1" and not replay:
        folder = b.ROOT / "evaluation"
        previous = {line.split("\t")[0].casefold()
                    for name in ("fresh", "model_pair", "v3", "holdout")
                    for line in (folder / (name + ".tsv")).read_text(encoding="utf8").splitlines()}
        filename = "v4.tsv"
        if os.getenv("KIYRA_V5") == "1":
            previous.update(line.split("\t")[0].casefold() for line in
                            (folder/"v4.tsv").read_text(encoding="utf8").splitlines())
            filename = "v5.tsv"
        size = 24
        if os.getenv("KIYRA_V6") == "1":
            previous.update(line.split("\t")[0].casefold() for line in
                            (folder/"v5.tsv").read_text(encoding="utf8").splitlines())
            filename, size = "v6.tsv", 100
        rows = [line.split("\t") for line in
                (folder / filename).read_text(encoding="utf8").splitlines()]
        names = {q.casefold() for q, _ in rows}
        if len(rows) != size or len(names) != size or names & previous or any(not all(r.split("|")) for _, r in rows):
            raise ValueError("Invalid or duplicate trial questions")
        return [(q, rubric.split("|")) for q, rubric in rows]
    if os.getenv("KIYRA_V3") == "1" and not replay:
        old = {q.casefold() for q, _ in b.cases()}
        old.update(line.split("\t")[0].casefold() for line in (b.ROOT/"evaluation/model_pair.tsv").read_text(encoding="utf8").splitlines())
        old.update(line.split("\t")[0].casefold() for line in
                   (b.ROOT/"evaluation/fresh.tsv").read_text(encoding="utf8").splitlines())
        rows = [line.split("\t") for line in
                (b.ROOT/"evaluation/v3.tsv").read_text(encoding="utf8").splitlines()]
        names = {q.casefold() for q, _ in rows}
        if len(names) != 24 or len(rows) != 24 or names & old:
            raise ValueError("Invalid V3 questions")
        return [(q, checks.split("|")) for q, checks in rows]
    if replay:
        return b.cases()
    rows = [line.split("\t") for line in (b.ROOT/"evaluation/fresh.tsv").read_text(
        encoding="utf8").splitlines()]
    questions = {q for q, _ in rows}
    if len(rows) != 24 or len(questions) != 24 or questions.intersection(q for q, _ in b.cases()):
        raise ValueError("Invalid fresh question set")
    return [(q, rubric.split("|")) for q, rubric in rows]


def packet(rows, results, key):
    for n, (q, checks) in enumerate(rows, 1):
        for letter in "AB":
            code = f"{n:03}{letter}"
            row = results[f"{n}:{key[code]}"]
            yield dict(id=code, question=q, checks=checks, answer=row["answer"],
                       streamed=row["streamed"], met=[None]*len(checks), accurate=None,
                       complete=None, no_invented_claims=None, note="")


def score(folder, review, replay=False):
    key = b.read(folder/"key.json")
    results = b.read(folder/"results.json")
    rows = bank(replay)
    expected = list(packet(rows, results, key))
    votes = b.read(review)
    if len(votes) != len(expected):
        raise ValueError("Incomplete packet")
    baseline, candidate = arms()
    passed = {baseline: set(), candidate: set()}
    for item, ref in zip(votes, expected):
        code = ref["id"]
        n = int(code[:3])
        arm = key[code]
        if {key[f"{n:03}{c}"] for c in "AB"} != set(passed):
            raise ValueError("Invalid pairing")
        if any(item[k] != ref[k] for k in ("id","question","checks","answer","streamed")):
            raise ValueError(f"Changed review content at {code}")
        flags = item["met"] + [item[k] for k in ("accurate","complete","no_invented_claims")]
        if len(flags) != len(ref["checks"])+3 or any(type(v) is not bool for v in flags):
            raise ValueError(f"Unreviewed {code}")
        if all(flags) and not b.blocked(results[f"{n}:{arm}"]):
            passed[arm].add(n)
    if os.getenv("KIYRA_V4") == "1":
        from realtime.qwen_candidate import exact
        from realtime.verified import solve
        verified = {n for n,(q,_) in enumerate(rows,1) if candidate in ("v5", "v6") and solve(q) is not None}
        numeric = {n for n,(q,_) in enumerate(rows,1) if n not in verified and exact(q) is not None}
        groups = {"calculation": numeric, "other": set(range(1,len(rows)+1))-numeric-verified}
        if candidate in ("v5", "v6"):
            groups["JS/SQL supported"] = verified
        if candidate == "v6":
            groups["technical"] = groups.pop("other")
        for name, ids in groups.items():
            print(name, len(ids), "questions", {arm:len(ok & ids) for arm,ok in passed.items()})
    for arm in passed:
        times = [results[f"{n}:{arm}"]["first"] for n in range(1,len(rows)+1)]
        if candidate == "v6":
            valid = [v for v in times if v is not None]
            print(arm, "median first", round(statistics.median(valid), 3) if valid else None,
                  "output flags", sum(b.blocked(results[f"{i}:{arm}"]) for i in range(1,len(rows)+1)))
        print(arm, len(passed[arm]), "/", len(rows), "correct, first chunk within 1.5s",
              sum(t is not None and t <= 1.5 for t in times))
        if os.getenv("KIYRA_V3") == "1" or os.getenv("KIYRA_V4") == "1":
            print("Median total seconds", round(statistics.median(
                results[f"{n}:{arm}"]["total"] for n in range(1,len(rows)+1)), 2))
    print("Gains", sorted(passed[candidate]-passed[baseline]),
          "losses", sorted(passed[baseline]-passed[candidate]))


async def run(folder, replay=False):
    from ai.provider import OllamaProvider
    from config import settings
    if settings.answer_mode != "auto":
        raise ValueError("Set ANSWER_MODE=auto")
    rows = bank(replay)
    folder.mkdir(exist_ok=True, parents=True)
    if (folder/"review.json").exists():
        raise ValueError("Already complete. Use a new --out folder.")
    try:
        digest = b.local_models().get(MODEL)
    except OSError as exc:
        raise SystemExit("Start Ollama on 127.0.0.1:11434 and retry the same command.") from exc
    if not digest:
        raise ValueError("Install local qwen3.5:4b first")
    meta = dict(model=MODEL, digest=digest, ctx=settings.ollama_num_ctx,
                bank=hashlib.sha256(json.dumps(rows).encode()).hexdigest(),
                commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=b.ROOT,text=True).strip())
    if os.getenv("KIYRA_V3") == "1":
        meta["version"] = 3
    if os.getenv("KIYRA_V4") == "1":
        meta["version"] = {"v6": 6, "v5": 5}.get(arms()[1], 4)
    manifest = folder/"manifest.json"
    if manifest.exists() and b.read(manifest) != meta:
        raise ValueError("Changed trial. Use a new --out folder.")
    b.write(manifest, meta)
    path = folder/"results.json"
    results = b.read(path) if path.exists() else {}
    provider = OllamaProvider(base_url="http://127.0.0.1:11434", model=MODEL)
    try:
        await provider.complete([{"role":"user","content":"Reply OK"}],max_tokens=12)
        for n,(q,_) in enumerate(rows,1):
            for arm in (arms() if n%2 else arms()[::-1]):
                label = f"{n}:{arm}"
                if label in results:
                    continue
                print(label, flush=True)
                with contextlib.redirect_stdout(io.StringIO()):
                    with patch.dict(os.environ, KIYRA_V5="1" if arm in ("v5", "v6") else "0",
                                    KIYRA_V6="1" if arm == "v6" else "0"):
                        row = await asyncio.wait_for(b.generate(provider,q,arm != "plain"),120)
                if not row["answer"].strip():
                    raise RuntimeError("Empty response. Resume to retry.")
                results[label] = row
                b.write(path,results)
    finally:
        if hasattr(provider,"aclose"):
            await provider.aclose()
    key = {}
    for n in range(1,len(rows)+1):
        for c,arm in zip("AB",random.SystemRandom().sample(arms(),2)):
            key[f"{n:03}{c}"] = arm
    b.write(folder/"key.json",key)
    b.write(folder/"review.json",list(packet(rows,results,key)))
    print("Share only", folder/"review.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["run","score"])
    parser.add_argument("--out",type=Path)
    parser.add_argument("--replay", action="store_true", help="Use the historical 100 prompts for regression only")
    parser.add_argument("--review",type=Path)
    parser.add_argument("--v3", action="store_true")
    parser.add_argument("--v4", action="store_true")
    parser.add_argument("--v5", action="store_true", help="Compare V4 against V5")
    parser.add_argument("--v6", action="store_true", help="Compare V5 against V6 on 100 questions")
    args = parser.parse_args()
    os.environ["KIYRA_V6"] = "1" if args.v6 else "0"
    if args.v6:
        if args.v5 or args.v4 or args.v3 or args.replay:
            parser.error("Use --v6 alone")
        args.v5 = True
        args.out = args.out or Path.home()/"KiyraQwenV6"
    os.environ["KIYRA_V5"] = "1" if args.v5 else "0"
    if args.v5:
        if args.v4 or args.v3 or args.replay:
            parser.error("Use --v5 alone")
        args.v4 = True
        args.out = args.out or Path.home()/"KiyraQwenV5"
    if args.v4 and (args.v3 or args.replay):
        parser.error("Use --v4 alone")
    os.environ["KIYRA_V4"] = "1" if args.v4 else "0"
    if args.v4:
        os.environ["ANSWER_MODE"] = "auto"
        args.out = args.out or Path.home()/"KiyraQwenV4"
    os.environ["KIYRA_V3"] = "1" if args.v3 else "0"
    if args.v3:
        os.environ["ANSWER_MODE"] = "auto"
        if args.replay:
            parser.error("Use a fresh packet for V3")
        args.out = args.out or Path.home()/"KiyraQwenV3"
    if not args.out:
        args.out = Path.home()/("KiyraQwenReplay" if args.replay else "KiyraQwenV2")
    if args.action == "run":
        asyncio.run(run(args.out,args.replay))
    else:
        score(args.out,args.review or args.out/"review.json",args.replay)
