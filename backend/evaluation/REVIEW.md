# Local review and evaluation

Run commands from backend with Ollama available on loopback port 11434.

## Kiyra sessions

Set KIYRA_CORE=coder or KIYRA_CORE=4b before starting the backend. These profiles
rank local technical notes from realtime/reference.tsv and built-in references.
No evaluation file is indexed. See [ENGINE.md](ENGINE.md) for hybrid search, code review and the integrated regression runner.
Planning splits up to six parts and adds guidance to the prompt.

Set KIYRA_REVIEW=1 to buffer compact model answers until checks finish.
A warning or empty draft triggers one replacement attempt. A second failed check
raises an error. A provider connection failure must be resolved separately.
The checks catch selected defects and cannot certify factual correctness.
Use KIYRA_REVIEW=code for compact implementations only, or 0 for incremental delivery.
Computed answers and contextual routes bypass this additional review.

Run `uv run python tools/core_check.py --live --fresh` for an integrated
regression check. The command defaults to coder. Archive fresh.json between runs
as subsequent runs overwrite it. Compare first visible text and total time
separately. Buffered output can take the entire generation time to appear.

## Blind pilot

Run `uv run python tools/model_pair.py run --release` on a dedicated Ollama
instance. This compares the two raw models with the same instructions and unloads
each after use. It does not measure review mode. Resume interrupted generation
with the same command. Use a new --out directory for a separate run.

Share only ~/KiyraRelease/review.json with the reviewer. Keep key.json and
results.json private until grading is complete. Set accurate, complete,
no_invented_claims and each met entry to booleans. Explain each rejection in note.
Save as graded.json and run from PowerShell

    uv run python tools/model_pair.py score --release --review "$HOME\KiyraRelease\graded.json"

The first four tasks also require passing independent examples in a restricted
AST interpreter in a separate process. Unsupported syntax, worker timeouts and
mismatches block a strict pass. Never execute the submitted code directly.
Record unchecked separately from actual counterexamples. The other eight tasks
require manual assessment. A published set becomes regression material after
review. Use new independently authored questions for release decisions.
