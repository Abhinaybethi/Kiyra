# Live session upgrade

Use Kiyra for practice or where assistance is permitted. Get consent before capturing any meeting. These commands assume the existing Windows setup.

## Start and check

1. Optionally start `python desktop/watch_model.py` from the repository root before the normal launcher. Leave this console open. It probes a real completion, monitors only its own process and attempts two CPU restarts after a startup failure or exit. It does not monitor a reused server, detect a hung process after startup or retry an interrupted question. Stop it with Ctrl+C after Kiyra exits.
2. Launch Kiyra normally. Auto length is the backend default. An explicit setting still wins. Set `$env:ANSWER_MODE = "auto"` before backend startup to override a detailed setting in the environment file.
3. In a fresh practice session focus the overlay and press F8. Start listening, play “What is PM2?” through the selected system output and press Send after the finalized transcript appears. Look for recent frames, recognized speech and an audio answer. Check the response yourself. The timer is server latency, excluding speech capture. The panel requires an exact transcript match after whitespace and case normalization. Edited turns may not register.
4. Follow up with “Why would you use it?” and switch to “Explain Nginx.” Verify the explanation switches topics. Disconnect and reconnect in a test session. Speech queued during the outage is intentionally discarded.

## Meeting notes

Start notes in F8 only after consent. Refresh for a snapshot or export Markdown. Closing the panel pauses note collection. Clear erases the panel buffer only. Kiyra's normal backend session storage is independent. The buffer holds the latest 5,000 finalized system audio segments. Local microphone speech may be absent. English keyword matches suggest decisions, tasks, timing and questions. Review them before sharing. The panel is a separate visible window.

## Practice and validation

Run from backend with dependencies installed.

~~~powershell
uv run pytest tests/ -q
uv run python tests/integration/practice_review.py
uv run python tests/integration/live_readiness.py --count 500
uv run python tests/integration/live_readiness.py --start 411 --count 5 --output "$env:TEMP/kiyra-followups.jsonl"
uv run python tests/integration/live_continuous.py
~~~

The practice drill uses eleven cases and self-ratings. Listing the bank is offline. With --output the runner creates one real local session per case using the integration harness authentication. Use a test profile and keep reports private. It stops after three failed cases. Cases 411–460 include setup turns. The 500 cases are template-generated, with 550 submissions in total. Streaming time measures the first nonempty delta, which may be a heading. Inspect answers and warnings. A received answer does not establish correctness. Leave scores blank until reviewed. The separate continuous audio harness needs Windows SAPI and running services. It injects audio frames and does not exercise the physical loopback device.

For a comparison use identical cases, model, profile and hardware across revisions. Review correctness (30), relevance (20), supported personal detail (15), natural speech (10), structure (10), continuity (10) and speed (5). Record failures separately and include them in the denominator. No live benchmark is bundled.
