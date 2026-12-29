"""Run from backend with uv run python tools/handbook_live.py handbook.pdf.

Starts a separate saved interview. Only the question goes to the backend.
Review flags are prompts for human inspection, never accuracy scores.
"""
import argparse
import asyncio
import inspect
import json
import os
from pathlib import Path
import re
from statistics import median
from time import perf_counter, strftime
from urllib.request import Request, urlopen

from pdfminer.high_level import extract_text
import websockets
import websockets.exceptions


def baseline(path):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
    if [r["id"] for r in rows] != list(range(1, 113)):
        raise ValueError("The baseline needs one ordered record for each question (1-112)")
    if any("session" not in r or "answer" not in r or not r["question"].strip() or not r["reference"].strip() for r in rows):
        raise ValueError("Incomplete baseline question or reference")
    return rows


def read_pairs(path):
    text = extract_text(str(path))
    parts = re.split(r"(?m)^ *(\d{3})\. +([^\n]+)\n", text)
    pairs = []
    for n, q, body in zip(parts[1::3], parts[2::3], parts[3::3]):
        answer = re.split(r"EXPENSE TRACKER\s*/\s*INTERVIEW HANDBOOK|\f", body)[0]
        answer = " ".join(answer.split())
        if not answer or int(n) != len(pairs) + 1:
            raise ValueError(f"Check PDF layout near {n}")
        pairs.append((int(n), q.strip(), answer))
    if len(pairs) != 112:
        raise ValueError(f"Expected 112 handbook pairs, got {len(pairs)}")
    return pairs


CUES = {
    3: ["mysql", "sequelize", "express", "javascript"],
    9: ["req", "res", "next"],
    17: ["header", "payload", "sign", "encrypt"],
    35: ["cashfree", "verif"],
    40: ["sandbox", "production"],
    77: ["reverse proxy", "express", "3000"],
    86: ["test", "deploy"],
    105: ["ec2", "local"],
}


def review(n, data, first):
    flags = list(data.get("quality_warnings") or [])
    answer = (data.get("answer") or "").strip().lower()
    if not answer:
        flags.append("empty")
    if first is None or first > 1.5:
        flags.append("missing or slow first chunk")
    if (data.get("generation_metrics") or {}).get("finish_reason") == "length":
        flags.append("token limit")
    if not data.get("generation_metrics"):
        flags.append("check provider and metrics")
    flags.extend("check " + cue for cue in CUES.get(n, []) if cue not in answer)
    if re.search(r"\b(mongodb|react|stripe|razorpay|zero[- ]downtime)\b", answer):
        flags.append("verify implementation claim against handbook")
    return flags


async def receive(ws, targets):
    while True:
        event = json.loads(await ws.recv())
        kind, data = event["type"], event.get("payload") or {}
        if kind == "ping":
            await ws.send(json.dumps({"type": "pong", "payload": {}}))
        elif kind in ("session.error", "answer.cancelled"):
            raise RuntimeError(data.get("code") or kind)
        elif kind in targets:
            return kind, data


async def ask(ws, q):
    start = perf_counter()
    await ws.send(json.dumps({"type": "generate_answer",
                              "payload": {"question": q, "source": "manual"}}))
    first = active = None
    while True:
        kind, data = await receive(ws, {"answer.generating", "answer.streamed", "answer.generated"})
        if kind == "answer.generating":
            active = data.get("request_id")
        elif active and active != data.get("request_id"):
            continue
        elif kind == "answer.generated":
            return data, first, perf_counter() - start
        elif first is None and (data.get("delta") or "").strip():
            first = perf_counter() - start


def require_notes(hello):
    if hello.get("expense_notes_version") != 1:
        raise RuntimeError("Backend on port 8000 lacks the expected Expense Tracker version. "
                           "Restart the Kiyra backend from this checkout before rerunning.")
    print("Backend confirmed Expense Tracker notes v1")


def check_route(number, data):
    # Stable project-specific probes. Generic questions can legitimately use other routes.
    route = data.get("rag")
    if number in {1, 35, 45, 76, 101, 111} and route != "expense_notes":
        raise RuntimeError(f"Q{number} used {route!r}, expected expense_notes. "
                           "Check project selection and backend version.")


async def run(pairs, output, prior=None):
    token = os.getenv("KIYRA_TEST_TOKEN") or os.getenv("KIYRA_AUTH_TOKEN")
    headers = {"Authorization": "Bearer " + token} if token else {}
    with urlopen("http://127.0.0.1:8080/v1/models", timeout=5) as res:
        models = [m["id"] for m in json.load(res)["data"]]
    print("Local model server advertises", models)
    if not models:
        raise RuntimeError("No local model loaded")
    req = Request("http://127.0.0.1:8000/api/interviews",
                  json.dumps(dict(interview_type="behavioral", mode="live", difficulty="medium",
                                  question_count=10, title="Expense handbook regression")).encode(),
                  headers={**headers, "Content-Type": "application/json"})
    with urlopen(req, timeout=10) as res:
        sid = json.load(res)["id"]
    key = "additional_headers" if "additional_headers" in inspect.signature(websockets.connect).parameters else "extra_headers"
    url = f"ws://127.0.0.1:8000/api/interviews/{sid}/ws"
    with output.open("x", encoding="utf-8") as out:
        print("Saving to", output.resolve())
        async with websockets.connect(url, **{key: headers}) as ws:
            _, hello = await asyncio.wait_for(receive(ws, {"session.connected"}), 15)
            require_notes(hello)
            await ws.send(json.dumps({"type": "interview.focus", "payload": {
                "portfolio": ["expense"], "brief": "Expense Tracker project"}}))
            flagged = fast = replaced = 0
            timings = []
            for n, q, ref in pairs:
                data, first, total = await asyncio.wait_for(ask(ws, q), 90)
                check_route(n, data)
                flags = review(n, data, first)
                replaced += any("Project claim replaced" in f for f in flags)
                if first is not None:
                    timings.append(first)
                flagged += bool(flags)
                fast += first is not None and first <= 1.5
                row = dict(id=n, session=sid, retrieval=data.get("rag"), advertised_models=models, question=q,
                           reference=ref, answer=data.get("answer"), first_seconds=first,
                           total_seconds=total, metrics=data.get("generation_metrics"), flags=flags)
                if prior:
                    old = prior[n-1]
                    row["baseline_session"] = old["session"]
                    row["answer_changed"] = old["answer"] != row["answer"]
                    if first is not None and old.get("first_seconds") is not None:
                        row["first_delta_seconds"] = round(first - old["first_seconds"], 4)
                print(json.dumps(row, ensure_ascii=False), file=out, flush=True)
                print(n, data.get("rag"), round(total, 3), flags, flush=True)
    if timings:
        print(f"Median first visible chunk {median(timings):.3f}s. Project claim replacements {replaced}.")
    print(f"{len(pairs)} completed, {fast} streamed within 1.5s, {flagged} flagged. Review all answers for accuracy.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Handbook PDF or previous complete JSONL run")
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--count", type=int, default=112)
    parser.add_argument("--parse-only", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.start <= 112 or args.count < 1:
        parser.error("Use start 1-112 and positive count")
    if not args.source.is_file():
        parser.error(f"File not found at {args.source.resolve()}. Supply the PDF or a complete JSONL run.")
    try:
        prior = baseline(args.source) if args.source.suffix.lower() == ".jsonl" else None
        pairs = ([(r["id"], r["question"], r["reference"]) for r in prior]
                 if prior else read_pairs(args.source))
    except (KeyError, ValueError, TypeError, AttributeError) as exc:
        parser.error(f"Cannot read handbook input ({exc})")
    pairs = pairs[args.start-1:args.start-1+args.count]
    print(len(pairs), "pairs ready")
    if not args.parse_only:
        path = Path.home() / strftime("Kiyra_handbook_%Y%m%d_%H%M%S.jsonl")
        try:
            asyncio.run(run(pairs, path, prior))
        except (OSError, RuntimeError, websockets.exceptions.WebSocketException) as exc:
            raise SystemExit(f"Stopped ({type(exc).__name__}: {exc}). Check model 8080, backend 8000 and sign-in. Completed rows are retained.")
