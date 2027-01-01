"""Exercise Core with isolated manual questions, without live user data."""
import argparse
import asyncio
import os
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import blind, foundation
from realtime import core, answer_path

QUESTIONS = (
    "A Promise handler returns a second promise which later rejects. What will the next catch receive and why?",
    "In Express 5 how should error middleware handle an error after streaming has started?",
    "In Sequelize how would you model one passport per citizen? Explain hasOne, belongsTo and the foreign key.",
    "In React how should a useEffect subscription change when the room ID changes?",
    "When a Node writable stream signals backpressure, should I resend the last chunk? Explain.",
    "Write SQL to count parcels per depot and list only depots with three or more parcels from parcels(id, depot_id).",
    "Explain precision and recall when a classifier never predicts positive but the dataset contains positives.",
    "Write Python to traverse a tree breadth first with a deque. Each node has children and a value. Return values and explain complexity.",
    "Calculate (48 + 15) / 7.",
)


FRESH = (
    "A cache stores an in-flight Promise per key. When a load rejects, how do you allow a retry without deleting a newer entry?",
    "An Express endpoint pipes a CSV export to a client. What changes if the database fails before the first write versus halfway through?",
    "A Sequelize project needs one optional settings row per tenant. Where should the constraint live and how do simultaneous inserts behave?",
    "A React useEffect opens a price feed for a ticker. Show a minimal subscription that stays correct when the ticker changes rapidly.",
    "A Node writable returns false and then emits an error before drain. Should a producer keep waiting? Explain the failure path.",
    "Write SQL for sensors(id) and readings(sensor_id, value) returning each sensor and its count of non-null readings, including zero.",
    "A spam detector marks all 120 messages as safe. Thirty were spam. With spam positive, give the confusion counts, precision and recall.",
    "Write Python using a deque to return just the last value on each level of a binary tree with left, right and value fields. Explain auxiliary and output complexity.",
    "Calculate (95 - 11) / 7.",
)


async def check(provider, path, fresh=False):
    rows = []
    if not core.active(provider):
        raise RuntimeError("Unexpected provider for this profile")
    questions, expected = (FRESH, "12") if fresh else (QUESTIONS, "9")
    for i, question in enumerate(questions, 1):
        trace = {}
        token = answer_path.audit.set(trace)
        try:
            row = await asyncio.wait_for(blind.generate(provider, question, True), 120)
        except TimeoutError as exc:
            raise RuntimeError(f"Question {i} exceeded the 120s evaluation deadline") from exc
        except RuntimeError as exc:
            raise RuntimeError(f"Question {i}: {exc}") from exc
        finally:
            answer_path.audit.reset(token)
        runtime = trace["runtime"]
        if runtime["profile"] != core.profile() or runtime["model"] != provider.model_name:
            raise RuntimeError("Wrong model or profile")
        flags = list(row["warnings"])
        if blind.blocked(row) or row["first"] is None:
            flags.append("Invalid or incomplete stream")
        if runtime.get("missing_literals"):
            flags.append("Question literals missing")
        if i == len(questions) and (runtime["route"] != "computed" or row["answer"] != expected):
            flags.append("Calculation bypass failed")
        rows.append(dict(row, question=question, runtime=runtime, flags=flags))
        blind.write(path, rows)
        print(i, runtime["route"], "first", row["first"], "total", round(row["total"], 2),
              "flags", flags, flush=True)
    if not any(r["runtime"]["route"] == "compact" and r["runtime"].get("sources") for r in rows):
        raise RuntimeError("No grounded compact request observed")
    print("Review answers manually:", path)
    return int(any(r["flags"] for r in rows))


async def live(provider, folder, fresh):
    from ai.provider import AIProviderError
    try:
        tags = await asyncio.to_thread(blind.local_models)
    except (OSError, ValueError, KeyError) as exc:
        raise RuntimeError(f"Cannot list models at 127.0.0.1:11434 ({exc}). Check ollama list and start Ollama.") from exc
    if provider.model_name not in tags:
        raise RuntimeError(f"Missing local model {provider.model_name}. Check ollama list.")
    print(f"Warming {provider.model_name} before timing questions...", flush=True)
    for attempt in range(2):
        try:
            stream = await provider.complete([{"role":"user", "content":"Reply OK"}],
                                             stream=True, temperature=0, max_tokens=8)
            async with asyncio.timeout(120):
                output = "".join([chunk async for chunk in stream])
            if not output.strip():
                raise AIProviderError("Warmup produced no text")
            break
        except (AIProviderError, TimeoutError) as exc:
            detail = str(exc) or "120s warmup deadline exceeded"
            if attempt:
                raise RuntimeError(f"Warmup failed: {detail}") from exc
            print(f"Warmup failed: {detail}. Retrying once...", flush=True)
            await asyncio.sleep(1)
    return await check(provider, folder/("fresh.json" if fresh else "live.json"), fresh)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=list(core.MODELS), default="coder")
    parser.add_argument("--live", action="store_true", help="Use actual local Ollama generation")
    parser.add_argument("--fresh", action="store_true", help="Use a separate live regression set")
    args = parser.parse_args()
    if args.fresh and not args.live:
        parser.error("--fresh requires --live")
    with patch.dict(os.environ, KIYRA_CORE=args.profile, ANSWER_MODE="auto",
                    KIYRA_V3="0", KIYRA_V4="0", KIYRA_V5="0", KIYRA_V6="0"):
        folder = Path.home()/"KiyraFoundation"/args.profile
        if args.live:
            from ai.provider import get_provider
            folder.mkdir(parents=True, exist_ok=True)
            try:
                raise SystemExit(asyncio.run(live(get_provider(), folder, args.fresh)))
            except (RuntimeError, OSError) as exc:
                raise SystemExit(f"Core check incomplete. {exc}") from None
        foundation.Probe.model_name = core.MODELS[args.profile]
        foundation.quick()
        asyncio.run(foundation.audit_sessions(folder))
