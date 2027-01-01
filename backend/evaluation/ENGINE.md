# Core retrieval and regression

From the repository root, start a new backend with the coder profile. Close
existing Kiyra processes first so the new settings are inherited. Ollama must
already have qwen2.5-coder:7b. Settings are local to this PowerShell window.

```powershell
$env:KIYRA_CORE = "coder"
$env:ANSWER_MODE = "auto"
$env:KIYRA_REVIEW = "code"
python desktop/run_overlay.py
```

## Runtime

Both generation paths call the same bounded search over reference.tsv, the
Core notes and technical_v6 notes. Only repository-authored material enters
the system prompt. Never put private history or evaluation data in these files.
Each TSV line has three tab-separated fields for search terms, source URL
and a short fact in your own words. Restart to refresh the in-memory index.

Search combines domain matches, inverse document frequency and normalized
cosine similarity. A background worker loads an already cached MiniLM model
on CPU with local_files_only. No downloads or hash embeddings are used by this
index. Under cold start, contention, missing dependencies or a 120 ms deadline,
lexical ranking still runs. KIYRA_SEMANTIC=0 forces lexical search.
Inspect generation_metrics.retrieval and reference_urls to see the actual path.
A matching reference is evidence for drafting and does not prove the final claim.

Review modes apply to compact Core generation. Projects and conversation context
keep their original handling. Computations bypass model generation.

- 0 is the streaming default. A warning can arrive after you have seen output.
- code buffers implementation requests and leaves other answers streaming.
- 1 buffers every compact answer. A detected issue can trigger one replacement
  draft. A repeated failed check stops that answer. This adds latency.

The validation field distinguishes no-code, unchecked, syntax-only,
empty-schema-only, examples-pass, mismatch, syntax and schema. Warnings
are heuristic. Do not treat a lack of warnings as verification.

JavaScript uses Node syntax checking if installed. JSX and TypeScript are
unchecked. Generated JavaScript never runs. Python uses syntax checks and
a restricted interpreter for one def solve(x) with supported bounded values.
To add a runtime example, put a standalone line such as
`solve([1,2]) -> 3` in the question. SQL uses the declared schema and a
disposable query-only SQLite database with an authorizer and work limits.
No production data is accessed. Dialect differences can prevent validation.
Checks run in separate processes with a timeout. Unsupported cases remain
unverified. No generated code is passed to eval or exec.

## One-command regression

From backend, with the desktop closed, use a dedicated Ollama process.

```powershell
$env:KIYRA_REVIEW = "0"
uv run python tools/regress.py
```

The default suite runs twelve executable cases first and then 200 previously
used prompts. Use --limit 12 for just the first section. --offline only builds
prompts. The runner isolates conversation history and does not test audio or UI.
Do not compare model accuracy using --offline. Output defaults to
$HOME\KiyraRegression\results.json. A manifest pins the suite, model digest,
review settings and relevant source files. Repeat the same command to resume
an interruption. For a new experiment select a different --out directory.

For an independent bank use --bank path.json --out path. Supply a JSON array
with one question string per object and optional checks as an array of strings.
Previously used exact questions are rejected after case and space normalization.
Near duplicates still require independent review. The optional fixture format
is shown in evaluation/executable.json. Only the question is sent to the model.
SQL output rows are compared as multisets unless ordered is true.

An examples-pass result covers only the cases provided. Read the explanation,
assumptions, code and examples before scoring an answer as fully correct.
Failed or flagged rows return exit code 1. Interrupted generation returns 2.
A successful process exit can include needs-review rows. Do not publish it
as an accuracy percentage.
