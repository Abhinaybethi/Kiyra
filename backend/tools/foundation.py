"""Offline routing checks. No database profile, live interview, or model needed."""
import argparse
import asyncio
from collections import Counter
import contextlib
import io
import os
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import blind as b
from realtime import answer_path, qwen_candidate
from realtime.answer_scope import normalize_terms
from realtime.interview_turn import focus

CHECKS = (
    ("[6, -2, -4]", "[-2, -4]"), ("[7, 7]", "[-1, -1]"), ("logs 24.",),
    ("logs undefined.",), ("SUM(DISTINCT v) = 15", "AVG(v) = 7.0"),
    ("MIN(x) = -9", "COUNT(x) = 2"), ("33",), ("-47/2",),
    ("28/35 (80.00%)", "28/40 (70.00%)"), ("9/12 (75.00%)", "9/18 (50.00%)"),
)


def questions():
    return [line.split("\t")[0] for line in
            (b.ROOT/"evaluation/v6.tsv").read_text(encoding="utf8").splitlines()]


def quick():
    rows = questions()
    if len(set(rows)) != 100 or len(rows) != 100:
        raise ValueError("Unexpected V6 bank")
    for q in rows + ["What does 'node. js' print?", "Explain 'type orm' in JS"]:
        normalized = answer_path.preserve(q, normalize_terms(q))
        if answer_path.preserve(q, focus(normalized)) != q:
            raise ValueError("Question changed: " + q)
    for q, checks in zip(rows[90:], CHECKS, strict=True):
        answer = qwen_candidate.exact(q) or ""
        if not all(c in answer for c in checks) or (q in rows[96:98] and answer != checks[0]):
            raise ValueError("Computed answer mismatch: " + q)
    print("PASS: 102 input checks and 10 computed outputs. No model tested.")


class Probe:
    model_name = "qwen3.5:4b"
    provider_label = "ollama"

    def __init__(self):
        self.inputs = []

    async def complete(self, messages, **options):
        self.inputs.append(messages[-1]["content"])
        async def tokens():
            yield "Synthetic probe response."
        return tokens()


async def audit_sessions(folder):
    folder.mkdir(parents=True,exist_ok=True)
    traces, failures = [], []
    for n, question in enumerate(questions(),1):
        probe, trace = Probe(), {}
        token = answer_path.audit.set(trace)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                row = await asyncio.wait_for(b.generate(probe,question,True), 15)
        finally:
            answer_path.audit.reset(token)
        if not trace:
            raise RuntimeError("Missing trace. Check the installed session code.")
        trace["id"] = n
        final = trace["final_input"]
        errors = []
        if trace["original"] != question:
            errors.append("changed on entry")
        if final is not None and question not in final:
            errors.append("original missing from final prompt")
        if probe.inputs != ([] if final is None else [final]):
            errors.append("provider boundary mismatch")
        if n > 90 and (probe.inputs or row["answer"] != qwen_candidate.exact(question)
                       or row["answer"] != row["streamed"]):
            errors.append("computed answer bypass failed")
        trace["errors"] = errors
        traces.append(trace)
        if errors:
            failures.append(n)
    path = folder/"audit.json"
    b.write(path,traces)
    print("Simulated session routes:",dict(Counter(x["runtime"]["route"] for x in traces)))
    print("Local trace:",path)
    if failures:
        raise RuntimeError(f"Review question IDs {failures}")
    print("PASS: 100 isolated manual sessions. Answer accuracy and live audio remain unmeasured.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sessions", action="store_true")
    parser.add_argument("--out",type=Path,default=Path.home()/"KiyraFoundation")
    args = parser.parse_args()
    with patch.dict(os.environ, ANSWER_MODE="auto", KIYRA_V3="0", KIYRA_V4="0",
                    KIYRA_V5="1", KIYRA_V6="0"):
        quick()
        if args.sessions:
            asyncio.run(audit_sessions(args.out))
