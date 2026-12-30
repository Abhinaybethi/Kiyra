# Kiyra release review

Status — development build. No public release approved by this checklist.

## Start with a private Windows pilot

Use mock interviews or meetings where assistance and capture are allowed.
Use a separate local installation per tester. Keep the backend on loopback.
Do not distribute a developer database, .env, resumes, transcripts, model
files without redistribution rights, or saved session reports.

- [ ] Start from a clean Windows account. Verify install, restart, update, uninstall and recovery after a model disconnect.
- [ ] Disable KIYRA_DEV_AUTH_BYPASS and DEV_AUTH_BYPASS. Confirm a signed-out request to a protected route and an unauthenticated live socket are refused.
- [ ] Keep TRANSCRIPTION_VOCAB_FROM_PROFILE=false. The optional legacy lookup shares one cache across profiles. Use neutral vocabulary or isolate queries and caches by authenticated profile before enabling it.
- [ ] Replace the developer's built-in project examples with user-owned facts or label them clearly as demo material. Check two unrelated profiles for cross-account access to sessions, documents, retrieval and saved answers.
- [ ] Remove raw questions, answers and prompt fragments from default diagnostic logs. Show when audio is captured. Verify stop, export, retention and deletion with sample data.
- [ ] Keep capture visible and user-controlled. Review model, dependency and asset licenses before packaging. Sign and verify the Windows installer.

## Verify quality on a frozen build

Record the commit, model, quantization, hardware, microphone and answer mode.
Keep development questions separate from the release evaluation. The handbook and
sessions 583 and 584 are development examples.

1. From backend run `uv run python -m pytest tests/ -q`. From the repository root run `python desktop/run_overlay.py --check --voice --show-answers` with the expected services available.
2. Freeze at least 100 previously unseen questions before testing. Include incomplete speech, reordered comparisons, genuine React Query, SQL versus Sequelize, compound questions, unsupported personal claims, errors and runnable code.
3. Run the same prompts as text and natural speech on target machines. With permission, compare spoken words, final transcript, interpreted question, first visible content and completed answer. Test accents, pauses and changing audio devices.
4. Have reviewers mark each answer correct and complete, partial, wrong or clarification. Track unnecessary clarifications separately. Count a wrong answer shown during streaming even if the final answer fixes it. Run code examples against test cases.
5. Suggested pilot thresholds for clear questions are at least 95% correct and complete and a 95th percentile under 1.5 seconds from submission to useful content. Measure speech-end delay separately. Require zero observed fabricated project claims, critical errors or cross-profile disclosures. Block expansion on a critical failure.
6. Fix defects and run both the old regression set and a fresh holdout set. Publish limitations and a rollback path with each pilot build.

A passing replay verifies the tested examples only. The comparison checks detect some omitted terms. They cannot establish factual accuracy.
