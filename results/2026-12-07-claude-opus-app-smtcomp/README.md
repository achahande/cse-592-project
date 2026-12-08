# Claude Opus 5.5 (claude.ai app) on the SMT-COMP evaluation set

The 10 SMT-COMP picks of `results/2026-12-07-smtcomp-selection/`, with the same run numbers. The prompts are that folder's `prompts/NN_*.txt` files, pasted unedited.

The protocol is the same as `results/2026-12-07-claude-opus-app/README.md`: a new incognito chat per benchmark, code execution and web search off, Opus 5.5 at high effort, and the whole conversation copied into `runs/NN/transcript.txt`. The final answer lines go into `runs/NN/reply.txt`. Each run is checked with `scripts/check_answer.py` and logged in `runs.csv`.

For the sums-of-three-cubes benchmarks, the answer is also mapped back through the disguise (`meta.json` → `disguise.matrix`), and the transcript is read for recall of a published solution.
