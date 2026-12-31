"""Local opt-in checks. Creates a test session. --voice plays five questions
and captures system playback only during each test. Close other audio first.
--code checks a JavaScript answer using optional quickjs without host bindings.
"""
import argparse
import asyncio
import inspect
import json
import os
import re
import time
import urllib.error

import websockets
import websockets.exceptions

from stealth_overlay import _create_live_session
from llama_server import ModelServerLauncher

QUESTIONS = (
    ("What is JavaScript?", ("javascript",), 5),
    ("What is Node.js and Express.js?", ("node.js", "express.js"), 8),
    ("What is curring and throtlling?", ("currying", "throttling"), 8),
    ("Give an example of the second technique.", ("throttl",), 5),
    ("Explain middleware in Express.", ("middleware",), 8),
    ("What is Nginx?", ("nginx", "proxy"), 8),
    ("What is PM2?", ("pm2", "process"), 8),
    ("Compare Nginx and PM2.", ("nginx", "pm2", "proxy", "process"), 10),
)
VOICE = (("What is a database index?", "index"), ("What is a closure?", "closure"),
         ("Explain middleware.", "middleware"), ("What is a web server?", "server"),
         ("Explain inheritance.", "inheritance"))


def check_code(answer):
    import quickjs
    match = re.search(r"```(?:js|javascript)?\s*\n(.*?)```", answer, re.S | re.I)
    if not match:
        raise ValueError("No JavaScript block")
    for nums, target, expected in [([2, 7, 11], 9, [0, 1]), ([3, 3], 6, [0, 1]),
                                   ([-4, 0, 5], 1, [0, 2]), ([1], 2, [])]:
        ctx = quickjs.Context()
        ctx.set_memory_limit(8 * 1024 * 1024)
        ctx.set_time_limit(0.2)
        ctx.eval("const console={log(){}};\n" + match[1])
        actual = json.loads(ctx.eval(f"JSON.stringify(twoSum({json.dumps(nums)}, {target}))"))
        if not isinstance(actual, list) or sorted(actual) != expected:
            raise ValueError("Two Sum failed a test vector")


async def receive(ws, target):
    while True:
        event = json.loads(await ws.recv())
        kind, data = event.get("type"), event.get("payload") or {}
        if kind == "ping":
            await ws.send(json.dumps({"type": "pong", "payload": {}}))
        elif kind in ("session.error", "answer.cancelled"):
            raise RuntimeError(data.get("code") or kind)
        elif kind in target:
            return kind, data


async def speak(ws, question, keyword):
    from audio_loopback import LoopbackCapture
    loop = asyncio.get_running_loop()
    chunks = asyncio.Queue(maxsize=50)
    overflow = False

    def enqueue(frame):
        nonlocal overflow
        if chunks.full():
            overflow = True
            return
        chunks.put_nowait(frame)

    capture = LoopbackCapture(on_chunk=lambda b: loop.call_soon_threadsafe(enqueue, b))
    if not capture.start():
        raise RuntimeError("WASAPI playback unavailable")
    async def send_audio():
        while True:
            await ws.send(await chunks.get())
    task = asyncio.create_task(send_audio())
    try:
        proc = await asyncio.create_subprocess_exec(
            "powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
            "Add-Type -AssemblyName System.Speech; "
            "$v=New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            "$v.Speak($env:KIYRA_TEST_SPEECH)",
            env=dict(os.environ, KIYRA_TEST_SPEECH=question))
        try:
            if await asyncio.wait_for(proc.wait(), 15):
                raise RuntimeError("Windows speech synthesis failed")
        finally:
            if proc.returncode is None:
                proc.kill()
                await proc.wait()
        async with asyncio.timeout(15):
            while True:
                if task.done():
                    await task
                _, data = await receive(ws, {"transcript.segment"})
                if overflow:
                    raise RuntimeError("Audio sender dropped frames")
                if keyword in data.get("current", "").lower() and data.get("can_send"):
                    break
    finally:
        capture.stop()
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


async def run(args):
    import core_probe
    if core_probe.selected():
        core_probe.verify_backend("http://127.0.0.1:8000")
        ok, detail = core_probe.probe()
    else:
        ok, detail = ModelServerLauncher().probe_generation()
    print(detail)
    if not ok:
        raise RuntimeError("Start the model with run_overlay.py first")
    token = os.getenv("KIYRA_TEST_TOKEN") or os.getenv("KIYRA_AUTH_TOKEN")
    kwargs = {}
    if token:
        key = "additional_headers" if "additional_headers" in inspect.signature(
            websockets.connect).parameters else "extra_headers"
        kwargs[key] = {"Authorization": "Bearer " + token}
    cases = [] if args.voice_only else list(QUESTIONS)
    if args.code:
        cases.append(("Write a JavaScript function twoSum(nums,target) returning two indices "
                      "or [] when no pair exists. Explain time and space complexity.",
                      ("twosum", "time", "space"), 15))
    if args.voice or args.voice_only:
        cases.extend((q, (k,), 8) for q, k in VOICE)
    failures = []
    samples = []
    passed = 0
    ws = None
    in_voice_mode = False
    try:
        for i, (question, required, budget) in enumerate(cases, 1):
            voice = (question, required[0]) in VOICE
            phase = "connect"
            count, first = 0, None
            try:
                if ws is None:
                    session = _create_live_session("http://127.0.0.1:8000", auth_token=token)
                    ws = await websockets.connect(
                        f"ws://127.0.0.1:8000/api/interviews/{session}/ws", close_timeout=2, **kwargs)
                    _, hello = await asyncio.wait_for(receive(ws, {"session.connected"}), 10)
                    if not hello.get("live_prose_version"):
                        print("WARNING: old backend detected. Restart the backend after updating.")
                    in_voice_mode = False
                if voice:
                    phase = "voice capture/transcription"
                    if not in_voice_mode:
                        await ws.send(json.dumps({"type":"mode.set","payload":{"mode":"interview_listening"}}))
                        await asyncio.wait_for(receive(ws, {"mode.changed"}), 5)
                        await ws.send(json.dumps({"type":"listening.start","payload":{}}))
                        in_voice_mode = True
                    await asyncio.wait_for(receive(ws, {"listening.started"}), 8)
                    await speak(ws, question, required[0])
                phase = "generation"
                start = time.perf_counter()
                await ws.send(json.dumps({"type": "turn.send" if voice else "generate_answer",
                                          "payload": {} if voice else {"question":question,"source":"manual"}}))
                active = None
                async with asyncio.timeout(args.timeout):
                    while True:
                        kind, data = await receive(ws, {"answer.generating", "answer.streamed", "answer.generated"})
                        if kind == "answer.generating":
                            active = data.get("request_id")
                            continue
                        if active and active != data.get("request_id"):
                            continue
                        if kind == "answer.generated":
                            break
                        if data.get("delta", "").strip():
                            count += 1
                            first = first or time.perf_counter() - start
            except (TimeoutError, OSError, RuntimeError, websockets.exceptions.WebSocketException) as exc:
                if isinstance(exc, urllib.error.HTTPError) and exc.code in (401, 403):
                    print("Session access denied. Check sign-in and KIYRA_AUTH_TOKEN in this shell.")
                elif phase == "connect":
                    print("Check that the backend is listening on port 8000.")
                failures.append(i)
                if isinstance(exc, RuntimeError):
                    print(str(exc)[:180])
                print(f"{i} {phase} failed ({type(exc).__name__}) chunks={count} first={first}")
                if ws is not None:
                    try:
                        await ws.send(json.dumps({"type": "answer.cancel", "payload": {}}))
                    except (OSError, websockets.exceptions.WebSocketException):
                        pass
                    await ws.close()
                    ws = None
                if phase == "connect":
                    break
                continue
            elapsed = time.perf_counter() - start
            answer = (data.get("answer") or "").strip()
            samples.append((first, elapsed))
            metrics = data.get("generation_metrics") or {}
            issues = list(data.get("quality_warnings") or [])
            if not active:
                issues.append("missing generation ID")
            if metrics.get("finish_reason") == "length":
                issues.append("truncated")
            if answer.casefold().strip(" ?.") == question.casefold().strip(" ?."):
                issues.append("question repeated")
            if not first or not answer:
                issues.append("empty or missing stream")
            if any(word not in answer.lower() for word in required):
                issues.append("missing expected topic")
            if question in (QUESTIONS[1][0], QUESTIONS[2][0]) and (answer.count("Definition:") != 2 or answer.count("Details:") != 2):
                issues.append("expected two sections")
            if required[0] == "twosum":
                try:
                    check_code(answer)
                except Exception as exc:
                    issues.append(f"code check failed: {type(exc).__name__}")
            if (first or 0) > 2 or elapsed > budget:
                issues.append("latency target missed")
            print(f"{i} {'voice' if voice else 'text'} first={(first or 0):.3f}s total={elapsed:.2f}s "
                  f"chunks={count} chars={len(answer)} metrics={metrics} checks={issues or 'OK'}")
            if args.show_answers:
                print(answer)
            if issues:
                failures.append(i)
            else:
                passed += 1
    finally:
        if ws is not None:
            await ws.close()
    print(f"Completed {len(samples)}/{len(cases)} turns. "
          f"Passed {passed} structural and timing checks.")
    if samples:
        print(f"Slowest completion {max(t for _, t in samples):.2f}s from submission. "
              "Audio transcription time is separate.")
    if failures:
        raise SystemExit(f"Review turns {failures}")
    print("Transport checks passed. Review factual accuracy and personal claims separately.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--voice", action="store_true")
    parser.add_argument("--code", action="store_true")
    parser.add_argument("--voice-only", action="store_true", help="Skip text cases and play five spoken questions")
    parser.add_argument("--timeout", type=float, default=45, help="Generation deadline per question")
    parser.add_argument("--show-answers", action="store_true", help="Print responses locally for inspection")
    asyncio.run(run(parser.parse_args()))
