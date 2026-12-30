# Blind text benchmark

Freeze the build before reading holdout.tsv. Keep the questions and rubrics out of prompts, retrieval, examples and training. Retire this set after diagnosis and use fresh questions for the next release decision.

From backend on Windows, plug in the laptop, close Kiyra, free GPU memory and check that local Ollama is running. Use the installed Qwen tag. The desktop launcher starts Bonsai on port 8080 and stops only servers it owns.

~~~powershell
ollama list
uv run python tools/blind.py run --qwen qwen3.5:4b
~~~

Repeat the same command after interruption. Keep models, hardware, settings and source unchanged. Use a fresh --out directory if anything changes. The manifest checks Git HEAD, question bank and Qwen digest. Record the Bonsai file, driver, power mode and actual offload separately. Check nvidia-smi during both runs and ollama ps during Qwen. CPU fallback invalidates GPU speed comparisons.

Each model gets all 100 questions directly (temperature 0.2, 512-token cap) and through fresh Kiyra manual text sessions with normal routing, prompts, formatting and generation settings. Order alternates within each model. The session harness isolates storage, audio, profile and retrieval. Timings include session setup on the Kiyra path. Differences include decoding settings and runtime effects. A single run cannot establish causality.

Give only $HOME\KiyraBlind\review.json to an independent reviewer. Keep results.json and key.json private. Random letters change for each question. Style may still reveal the source. Inspect both streamed and final text. Set each met entry in rubric order to true or false, plus accurate, complete and no_invented_claims. Accept equivalent valid approaches. Check every claim and requested subpart, record reasons in note, and mark unresolved claims false. Verify code against normal and edge cases in isolation after inspection. Never automatically execute model output. Leave IDs, checks, questions and responses unchanged.

Save the graded review.json in the same folder and run

~~~powershell
uv run python tools/blind.py score
~~~

Any failed criterion, known token cutoff or unfinished fenced block costs the entire question. Require 100/100 for the proposed completeness target. Inspect paired losses and gains before changing prompts. Shared failures warrant checking the rubric and model capability. Passing this sample gives no guarantee on future inputs.
