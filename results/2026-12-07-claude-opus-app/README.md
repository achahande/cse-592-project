# Claude Opus 5.5 (claude.ai app) on the 10 synthetic benchmarks

The same 10 benchmarks as `results/2026-11-22-deepseek-flash-synth-unknown/`, with the same run numbers, asked through the claude.ai app (Pro plan) instead of an API.

## Prompts

`prompts/NN_<benchmark>.txt` is the `full_model/naive_v1` prompt (sha256 `ca4896ea0406…`), built with `prompt_for_benchmark`. The app has no system-prompt field, so the template's system line is the **first paragraph of the pasted message**. That is the one difference from the DeepSeek runs.

## Protocol, per benchmark

1. Open a **new incognito chat**: one benchmark per chat, nothing carried over.
2. In settings, turn off **code execution / analysis** and **web search**. The model must reason without tools, as DeepSeek did.
3. Choose **Opus 5.5** and the thinking/effort setting. Keep the same setting for all 10.
4. Paste the prompt file's full text, unedited, and note the time you send it.
5. When the reply finishes, note the time and copy the whole conversation, including the thinking summary if shown.

## Recorded per run

`runs/NN/reply.txt` (the reply), `runs/NN/transcript.txt` (the whole pasted conversation), and one row in `runs.csv`:
model, setting, time (manual), whether any tool ran, and the `check_answer` result.

## Limits

- The app shows only a summary of Claude's thinking, not the full trace.
- The app shows no token counts.
- Times are measured by hand.
- The app adds its own system prompt, which we can't see or change.

Report this as its own condition ("claude.ai app, tools off"), not as an API result.
