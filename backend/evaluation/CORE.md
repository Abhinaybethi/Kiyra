# Local Core profile

Core is opt-in. Use a dedicated local backend. No saved settings change. While enabled it overrides the active database provider for default provider requests throughout that backend, including warmup. Explicit model overrides keep the original resolution path. Ollama runs on 127.0.0.1:11434. Start it separately and check installed tags with `ollama list`.

In PowerShell from the repository root, close the previous desktop and backend first.

```powershell
$env:KIYRA_CORE = "coder"
$env:ANSWER_MODE = "auto"
python desktop/run_overlay.py
```

The launcher probes Ollama instead of starting Bonsai. A running backend with a different profile must be restarted. Check the console for profile=coder and configured=ollama/qwen2.5-coder:7b. A computed or reference route bypasses generation. Choose 4b explicitly for qwen3.5:4b or remove the variable with `Remove-Item Env:KIYRA_CORE` and restart both processes to revert. Keep legacy KIYRA_V3 through KIYRA_V6 flags unset. No automatic model swapping, forced unloading, or GPU placement is attempted.

## Local checks from backend

- `uv run python tools/core_check.py` exercises 100 isolated manual sessions with a simulated provider and separate computed-answer checks.
- `uv run python tools/core_check.py --live` runs nine sample turns with local inference and isolated retrieval. Add `--profile 4b` to test the smaller profile. Each run replaces its profile-specific live.json in ~/KiyraFoundation. Review answers and flags there. The command returns nonzero for warnings. The first request can include a cold start.
- The tests exclude audio, screen capture, saved resumes and real project retrieval. Treat these questions as regression checks. Measure accuracy separately on unseen questions.

## Limits

Retrieval uses up to two topic-matched offline notes with source URLs recorded in answer_path. Existing profile and project evidence stays on the contextual path. Missing facts are not automatically downloaded. The checks flag some missing code, incomplete formatting, complexity omissions and SQL name errors after streaming. They cannot prove factual correctness, prevent every unsupported claim or validate arbitrary programs. No generated code is executed by these checks.
