"""Local practice bank and WebSocket evaluation. Reports require human review."""
import argparse
import asyncio
import json
from pathlib import Path
import time

TOPICS = {
    "JavaScript": "closures|promises|hoisting|the event loop|async/await|prototypes|debouncing|throttling|currying|lexical scope|destructuring|microtasks",
    "Node": "streams|buffers|worker threads|the file system module|child processes|CommonJS|ES modules|backpressure|the thread pool|error handling|timers|graceful shutdown",
    "Express": "middleware|route parameters|routers|query strings|error middleware|JSON parsing|validation|status codes",
    "Database": "transactions|isolation levels|foreign keys|indexes|joins|deadlocks|connection pools|Sequelize associations|pagination|migrations",
    "Authentication": "JWT verification|cookie expiration|CSRF prevention|password hashing|authorization|session revocation|ownership checks|password resets",
    "Deployment": "Nginx|PM2|EC2|RDS|S3|reverse proxies|load balancing|deployment rollback",
}
PROJECTS = {
    "Expense Tracker": "expense creation|premium membership|payment verification|the leaderboard|expense deletion|expense editing|user totals|sign-in",
    "Group Chat": "room membership|message persistence|Socket.IO|media uploads|duplicate messages|session expiry|message ordering|private chats",
}
GENERAL = ["Explain {}.", "What problem does {} address? Give an example.",
           "Describe a common mistake involving {} and its fix.",
           "How would you test a feature involving {}?",
           "When would you use an alternative to {} and why?"]
PROJECT = ["How did you implement {}?", "Walk through the data flow for {}.",
           "What did you personally contribute to {}?", "How would you test {}?",
           "What could fail in {} and how would you recover?"]


def bank():
    for group, topics in {**TOPICS, **PROJECTS}.items():
        for topic in topics.split("|"):
            for template in PROJECT if group in PROJECTS else GENERAL:
                prefix = f"In your {group} project, " if group in PROJECTS else ""
                body = template.format(topic)
                yield group, [prefix + (body[0].lower() + body[1:] if prefix else body)]
    for topic in "a missed deadline|a difficult bug|a disagreement|critical feedback|an unfamiliar tool|a failed test|a change in scope|a team conflict".split("|"):
        for prompt in ["Describe how you handled {}.", "What did you learn from {}?",
                       "How did you communicate about {}?", "What would you do differently after {}?",
                       "How did you measure progress when dealing with {}?"]:
            yield "Behavioral", [prompt.format(topic)]
    for topic in "Nginx|PM2|Socket.IO|S3|JWT|bcrypt|Express|MySQL|Redis|FastAPI".split("|"):
        for follow in ["Why use it?", "What if it fails?", "Give an example.",
                       "How would you monitor that?", "What alternatives would you consider?"]:
            yield "Follow-up", [f"Explain {topic}.", follow]
    for task in "reverse a string|merge two sorted arrays|detect a linked list cycle|validate parentheses|find a duplicate|implement a queue|count word frequencies|find the longest unique substring".split("|"):
        for lang in ("Python", "JavaScript", "Java", "C++", "TypeScript"):
            yield "Coding", [f"Write {lang} code to {task}. Explain time and space complexity."]


async def ask(ws, question):
    start = time.monotonic()
    await ws.send(json.dumps({"type": "generate_answer",
                              "payload": {"source": "manual", "question": question}}))
    request = first = None
    async with asyncio.timeout(90):
        while True:
            event = json.loads(await ws.recv())
            kind, data = event["type"], event.get("payload", {})
            if kind == "ping":
                await ws.send('{"type":"pong"}')
            elif kind in {"error", "answer.cancelled", "answer.failed"}:
                raise RuntimeError(kind)
            elif kind == "answer.generating":
                request = data["request_id"]
            elif request and data.get("request_id") == request:
                elapsed = round(1000 * (time.monotonic() - start))
                if kind == "answer.streamed" and first is None and data.get("delta", "").strip():
                    first = elapsed
                if kind == "answer.generated":
                    answer = data.get("answer", "").strip()
                    if not answer:
                        raise ValueError("Empty answer")
                    return dict(question=question, answer=answer, first_ms=first,
                                total_ms=elapsed, warnings=data.get("quality_warnings"),
                                rag=data.get("rag"), reviewed_score=None)


async def evaluate(cases, output):
    from live_listening import create_session, websockets, ws_connect_headers
    errors = 0
    with Path(output).open("x", encoding="utf-8") as report:
        for index, (category, turns) in cases:
            row = dict(id=index, category=category, turns=[])
            try:
                sid = create_session()
                async with websockets.connect(
                        f"ws://localhost:8000/api/interviews/{sid}/ws",
                        additional_headers=ws_connect_headers()) as ws:
                    for question in turns:
                        row["turns"].append(await ask(ws, question))
            except Exception as exc:
                row["error"] = type(exc).__name__
                errors += 1
            print(json.dumps(row), file=report, flush=True)
            print(index, category, row.get("error", "received"))
            if errors >= 3:
                break
    return int(bool(errors))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--count", type=int, default=5)
    parser.add_argument("--output", help="Run live against localhost and create a new JSONL report")
    args = parser.parse_args()
    cases = list(enumerate(bank(), 1))
    if args.start < 1 or args.count < 1 or args.start + args.count - 1 > len(cases):
        parser.error("Select cases within 1 to 500")
    selected = cases[args.start-1:args.start-1+args.count]
    if args.output:
        raise SystemExit(asyncio.run(evaluate(selected, args.output)))
    for number, (category, turns) in selected:
        print(number, category, *turns, sep=" | ")
