# Local Qwen candidate

Run from backend with Ollama serving qwen3.5:4b on loopback. Close other inference workloads and keep power settings fixed. The trial uses just this model, independent of your saved provider. Keep the installed model and worktree unchanged when resuming.

~~~powershell
$env:ANSWER_MODE = "auto"
uv run python tools/qwen_trial.py run
uv run python tools/qwen_trial.py run --replay
~~~

The first run writes 48 responses to ~/KiyraQwenV2. The second writes 200 to ~/KiyraQwenReplay. Each trial checkpoints after every response. Rerun the interrupted command to resume. Use --out for a new destination. Each question gets a fresh manual text session with no retrieval or personal data, and a direct baseline. Order alternates. Compact prompts and direct calls use temperature 0.2 and 512 tokens. Existing specialized paths may use other settings. This comparison excludes audio, OCR, retrieval and multi-turn quality.

Submit only review.json from each folder for blind review. Keep their folders distinct. Check both stream and final output, including examples. Mark met in order, accurate, complete and no_invented_claims true or false. Record a specific reason on every failure. Accept correct alternatives. Resolve questionable decisions with a second reviewer before scoring. Avoid keyword-only judgments. Do not run untrusted generated code on the host.

Save each completed packet as graded.json alongside its original and run

~~~powershell
uv run python tools/qwen_trial.py score --review "$HOME\KiyraQwenV2\graded.json"
uv run python tools/qwen_trial.py score --replay --review "$HOME\KiyraQwenReplay\graded.json"
~~~

Each answer requires all checks to pass. Compare gains and losses by question. Historical questions are regression checks only. The fresh set is a small pilot. Never mix the two scores or treat a pilot as release certification.

For a manual trial, select Ollama and qwen3.5:4b as the active model, or set AI_PROVIDER=ollama and MODEL_NAME=qwen3.5:4b if there is no active database override. Restart the backend and check its provider and model log lines. Start the desktop with --no-model to avoid launching Bonsai. The compact path applies in auto mode to independent technical questions without a brief, screenshot, extra note or project evidence. Explicit styles and contextual turns retain their existing handling.
