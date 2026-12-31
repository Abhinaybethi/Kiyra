# Answer pipeline checks

Run from backend. Keep live defaults unchanged while investigating regressions.

1. Run `uv run python tools/foundation.py` for fast normalization and computed-answer checks.
2. Run `uv run python tools/foundation.py --sessions` with test dependencies installed. This exercises 100 separate manual submissions under V5 with synthetic generation and isolated retrieval. Inspect ~/KiyraFoundation/audit.json for the first stage that changed a question. Keep traces private. No model quality or audio is measured.
3. Restart the backend and desktop after updating. Inspect [ANSWER_PATH] in the desktop console. Profile reports environment flags. Route distinguishes computed answers, local references, compact requests and contextual requests. Configured model is not proof of inference, especially for local answers.
4. Optional model isolation test with local Ollama and both models installed. Run `uv run python tools/model_pair.py run --coder` on a dedicated server. It unloads each model after its batch. Grade only ~/KiyraCoderPair/review.json in a separate copy before consulting the key. Fill every criterion independently and explain each rejection. Run `uv run python tools/model_pair.py score --coder --review PATH_TO_GRADED_COPY`. Use a new --out directory for independent repeats.

The 90 technical questions are a regression set. A release decision needs a separate unseen set, recorded model digests, identical settings and a comparison of technical correctness, output failures and latency under actual deployment conditions. Keep deterministic cases separate. Never promote a profile on faster median completion alone.
