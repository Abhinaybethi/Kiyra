# Kiyra rehearsal for Windows

Use a separate practice session. Confirm the interview rules allow assistance and get permission before capturing anyone else's audio. A successful diagnostic measures a sample on your current setup and cannot guarantee correctness.

## Start

From the repository root, run the following in PowerShell.

~~~powershell
$env:ANSWER_MODE = "auto"
python desktop/run_overlay.py
~~~

An existing backend keeps its original settings. Restart that backend first if you want to change the answer mode. If startup reports generation unverified, check the model path and installed llama-server executable. Use the existing model supervisor in a separate terminal if needed.

~~~powershell
python desktop/watch_model.py
~~~

Select the intended profile, resume and job description. A developer profile may have different evidence. Use the same headset and playback device you plan to use tomorrow. Pause overlay listening to avoid duplicate capture during the automated check.

## Rehearse

Close other audio. With the backend and model still running, open another PowerShell in the repository root.

~~~powershell
python desktop/run_overlay.py --check --voice --show-answers
~~~

This selects an audio-capable desktop Python. Use Python 3.11 or newer. The test creates a separate local session, sends eight text prompts and plays five spoken questions through Windows. It captures system playback during each voice test. It assumes the local Bonsai server on 8080 and backend on 8000. For a login-protected backend, use a valid KIYRA_AUTH_TOKEN or KIYRA_TEST_TOKEN in the test shell. Never paste tokens into reports. The test does not inherit the desktop wizard's selected job description.

Look for 13 completed and 13 passed. The test checks the first nonempty stream chunk within two seconds of submission, per-question completion budgets, basic topic coverage, stream identifiers and quality warnings. The five voice prompts also require recognized keywords. Times exclude transcription. A correct keyword can appear in a wrong answer. Read each answer.

## Check the actual overlay

Resume listening and focus the overlay. Press F8, select Retest, then play three questions through system audio and press Send after each transcript. Use your own practice recordings. The panel measures from Send to the incoming response, excluding transcription and rendering. Aim for three consecutive turns with a first chunk within two seconds, completion within ten seconds, no dropped frames and no quality warnings. The result expires after three minutes without another completion.

1. Ask what Nginx does. Check that it can act as a reverse proxy forwarding HTTP requests to a Node.js server.
2. Ask how PM2 differs. Check that it manages processes and can restart a crashed application. It does not forward HTTP requests to Node.js.
3. Ask how your Group Chat project handles private media. Verify every personal claim against the loaded project evidence. Check whether it distinguishes storage in S3 from authorization and temporary signed access.

Stop relying on the assistant if the transcript changes the meaning, the answer repeats an old turn, or it invents personal details. Practice explaining the same topics without the assistant.

## Full local regression

~~~powershell
Set-Location backend
uv run python -m pytest tests -q --tb=short
~~~

Native Tk, Windows audio, the physical GPU and the installed model need validation on the target laptop. The offline practice scores do not certify this live path.
