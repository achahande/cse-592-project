# Results log

A running record of experiments, newest first. Each entry gives enough detail to reproduce it: benchmark, solver settings, model, prompt (name and sha256), outcome and cost. Single runs are anecdotes, not findings, and are labelled as such.

---

## 2026-12-07 · Z3 with a matched time budget on 3 DeepSeek-solved benchmarks

**Question:** does Z3 solve benchmarks DeepSeek solved, if Z3 gets at least as much time as the LLM? This tests the main caveat of the 2026-11-22 entry (10 s per Z3 run vs. 1–4 min per LLM call).

**Setup**

- **Benchmarks:** 3 of the 7 that `deepseek-flash` solved on 2026-11-22 (runs #1, #3, #4 there):

  | Benchmark | Planted model | DeepSeek time | Completion tokens |
  |---|---|---|---|
  | `synth/bounded/n3/000069-unknown` | x1 = 164, x2 = 807, x3 = −337 | 116 s | 26,821 |
  | `synth/unbounded/n3/000039-unknown` | x1 = 6,598, x2 = 16,152,418, x3 = 65,776 | 100 s | 23,384 |
  | `synth/unbounded/n3/000048-unknown` | x1 = 14,807, x2 = 17,456,078, x3 = 2,964 | 221 s | 51,764 |

- **Z3:** 4.16.0, in two experiments run one after the other, on an otherwise idle Apple M5 laptop (4 performance + 6 efficiency cores) on AC power.
  - **A, long runs:** 2 runs × 300 s ({`default`, `qfnia`}, seed 0), 2 at a time.
  - **B, restarts:** 30 runs × 10 s (seeds 0–14 × {`default`, `qfnia`}).
- **How they ran:** 000069 ran alone, with B 4 at a time. 000039 and 000048 ran at the same time as each other, with B 2 at a time each. In both cases at most 4 Z3 processes ran at once.
- **Commands:**
  - `python scripts/z3_budget.py benchmarks/synth/bounded/n3/000069-unknown`
  - `python scripts/z3_budget.py --restart-parallel 2 <folder>`, two at once, for the other two.
- **Raw data:** `z3_long` and `z3_restarts` in each benchmark's `meta.json` (32 runs each). The original 10 s verdict and the `-unknown` tags are unchanged.

**Calibration:** before the runs, we checked that running in parallel doesn't slow each run down. We timed a fixed (formula, strategy, seed) run alone and then as k identical copies at once (`z3_budget.py --calibrate`):

| Fixed run | 1 at once | 2 at once | 4 at once |
|---|---|---|---|
| `unbounded/n4_m4/000017`, `qfnia`, seed 1 | 8.34 s | 1.03× | 1.08× |
| `unbounded/n4_m5/000070`, `default`, seed 0 | 9.56 s | 1.02× | 1.02× |

At most 8% slowdown at 4 at once, so the parallel results are comparable to sequential ones.

**Outcome: Z3 solves none of the 3 under either budget**

| Benchmark | DeepSeek | Z3, original filter (6 × 10 s) | Z3, A (2 × 300 s = 600 s) | Z3, B (30 × 10 s = 300 s) |
|---|---|---|---|---|
| `bounded/n3/000069` | **solved**, 116 s | unknown | unknown (wall 300 s) | unknown (wall 81 s) |
| `unbounded/n3/000039` | **solved**, 100 s | unknown | unknown (wall 300 s) | unknown (wall 151 s) |
| `unbounded/n3/000048` | **solved**, 221 s | unknown | unknown (wall 300 s) | unknown (wall 151 s) |

No Z3 run crashed; all 96 ended with `reason_unknown = timeout`.

**Takeaways**

- On these 3 benchmarks, the LLM's advantage is not explained by its larger time budget.
- **A gave Z3 more time than DeepSeek used, on all 3.** Measured in wall time, that is 1.4× to 3× DeepSeek's time (1.4× on 000048, the closest case). Counting the time of both runs together, it is 2.7× to 6×.
- **B gave Z3 1.4× to 3× DeepSeek's time,** as total solver time spread over 30 seeds and both strategies.
- **Large numbers don't explain the failures.** 000069 has only small values (all |x| < 1000), yet Z3 fails on it too. The two unbounded ones have 8-digit values.
- **3 benchmarks: still anecdotal, not a rate.**
- **Next steps:**
  - run the same experiment on the other 4 DeepSeek-solved benchmarks;
  - read DeepSeek's reasoning traces to see how it found the values (`ask_llm.py --save` now keeps them; the 2026-11-22 batch did not);
  - add a second solver (cvc5 or Yices) under the same budget.

---

## 2026-11-22 · deepseek-flash on 10 Z3-unknown synthetic benchmarks

**Setup**

- **Benchmarks:** 10 picked at random (seed 592) from the 45 synthetic folders ending in `-unknown`, i.e. no `sat` in any of the 6 Z3 runs (4.16.0, 10 s, seeds 0–2 × {`default`, `qfnia`}).
- **LLM:** `deepseek-flash` (DeepSeek API), default settings of `scripts/ask_llm.py`, one call per benchmark, run one at a time.
- **Prompt:** `full_model/naive_v1`, sha256 `ca4896ea040656f0069f128901c7e7fa5677469104eb4a1fa7d4c8ac7ecc05b2`.
- **Check:** `scripts/check_answer.py <folder> --from-file <reply>`.
- **Raw data:** `results/2026-11-22-deepseek-flash-synth-unknown/`: the 10 replies and `runs.csv` (time, tokens, check result per run).

**Outcome: 7 / 10 solved, 0 wrong answers, 3 with no answer**

| # | Benchmark | Time | Completion tokens | `check_answer` |
|---|---|---|---|---|
| 1 | `bounded/n3/000069-unknown` | 116 s | 26,821 | solved |
| 2 | `unbounded/000013-unknown` | 312 s | 65,536 | no answer |
| 3 | `unbounded/n3/000039-unknown` | 100 s | 23,384 | solved |
| 4 | `unbounded/n3/000048-unknown` | 221 s | 51,764 | solved |
| 5 | `unbounded/n3/000071-unknown` | 276 s | 65,536 | no answer |
| 6 | `unbounded/n4/000004-unknown` | 117 s | 27,785 | solved |
| 7 | `unbounded/n4/000052-unknown` | 119 s | 30,464 | solved |
| 8 | `unbounded/n4_m4/000058-unknown` | 99 s | 24,922 | solved |
| 9 | `unbounded/n4_m5/000003-unknown` | 300 s | 65,536 | no answer |
| 10 | `unbounded/n5/000075-unknown` | 63 s | 14,970 | solved |

Benchmark paths are under `benchmarks/synth/`. Almost all completion tokens are reasoning tokens (all but 18–34 per solved run).

**Takeaways**

- **Every answer the model gave was correct.** All 7 replies satisfy every constraint, including values up to 8 digits (e.g. `x3 = -66980630`).
- **The 3 failures ran out of output tokens.** Each used exactly 65,536 reasoning tokens and returned an empty reply, so they are unfinished rather than wrong. Rerunning them with a larger `--max-tokens`, if the API allows it, would show whether more budget helps.
- **Not a fair comparison with Z3 yet.** Solved runs took 1–4 min per call, while each Z3 run had 10 s. Z3 with a similar time budget on these 7 is the matching baseline. (Done for #1, #3 and #4 on 2026-12-07: Z3 still returns unknown on all three; see that entry.)
- **Not yet checked:** whether the answers equal the planted models (in each `meta.json`) or are different valid models.

**Cost:** 1,722 s of calls (about 29 min), 2,491 prompt and 396,718 completion tokens. At DeepSeek's listed prices for `deepseek-flash` this is about $0.24 off-peak, $0.48 at peak.

**Not saved:** the reasoning traces. `ask_llm.py` writes only the final reply to stdout.

---

## 2026-11-12 · SMT-COMP QF_NIA set: competition history, Z3 4.16 and brute force

**Setup**

- **Instances:** SMT-LIB 2025 release, `QF_NIA` (25,452 instances), joined with SMT-COMP single-query results 2022–2026 (20-minute limit). Built and stored as described in HANDOFF.md, section "SMT-COMP benchmarks".
- **Z3:** 4.16.0, 10 s per run, seeds 0–2 × {`default`, `qfnia`}, on one 24-thread Windows laptop.
- **Brute force:** `fast_enumeration`, every point with |xᵢ| ≤ bound, with the box doubled from 1.

**Competition history**

- 189 instances have status sat but were never decided by any competition solver in 2022–2026. 133 are MathProblems, 56 VeryMax; the VeryMax ones are too large to prompt (median 320 KB).
- Another 2,664 were never decided and have status unknown.

**Outcome**

| Subset | n | Z3 4.16 `sat` | Brute force found | Bound |
|---|---|---|---|---|
| `math-unsolved` | 133 | 0 | 0 (all 97 cube instances searched completely) | 300 |
| `math-unsolved-disguised` | 111 | 0 | 0 (all 97 cube instances searched completely) | 300 |
| `math-solved-cubes` | 100 | 24 | 98 | 1000 |
| `math-solved-cubes-disguised` | 100 | 27 | 99 | 1000 |
| `math-open` | 45 | 0 | 0 (the 7 cube instances searched completely) | 300 |
| `real-ultimate` | 29 | 0 (28 unknown, 1 unsat) | — | — |
| `real-verymax` | 237 | 191 (46 unknown) | — | — |

Every Z3 model on the cube instances was checked to sum to k, translating disguised ones back with the stored change of variables (24 + 27 checked). No Z3 run crashed.

**Takeaways**

- **On the sums of three cubes some competitor solved, brute force beats Z3 by far:** 98/100 against 24/100. Most solutions are within ±16, and the largest found was (−358, −940, 957). This is the proposal's "dumb guesser" control, and on this family an LLM would have to beat brute force, not Z3.
- **The `math-unsolved` cube instances have no solution with all |xᵢ| ≤ 300.** Their published solutions have up to 17 digits. An LLM success there would most likely be recall, which is what the disguised copies are for.
- **Z3's success depends on form and configuration, not only on difficulty:**
  - The disguise changes which cube instances Z3 solves: 16 in both forms, 8 only original, 11 only disguised.
  - On VeryMax, `default`/seed 0 solved 1 of 45 instances that the other five configurations solved 21–31 of. So the one-run screen (237 of 2,028 unknown) was only a pre-filter, and the full check left 46 unknown.
- **`real-verymax` gives 46 real "Z3 fails, a model exists" instances,** each solved by some competition solver within 20 minutes. They have roughly 45–120 variables (median 87 in a sample of 50), which suits the RQ2 partial-guess mode better than full models.
- **Side finding:** `real-ultimate/000008` (`hard-ll.c_3`) is unsat in all 6 runs in under 0.01 s, while all 2023–24 competitors timed out or gave up. Not yet cross-checked with another solver.

**Cost:** Z3 checks about 47 + 35 + 14 + 42 min; screen 7 min; brute force about 20 min. No LLM calls.

---

## 2026-11-18 · Clause count m = 3, 4, 5 (unbounded, n = 4)

**Setup:** 100 benchmarks each with m = 4 and m = 5 clauses, stored in `benchmarks/synth/unbounded/n4_m4/` and `n4_m5/` (seeds 304, 305). Everything else is the same as the m = 3 set in `unbounded/n4/`: unbounded preset, n = 4, k = 1, d = 3, D = 3, Z3 4.16.0, 10 s per run, seeds 0–2 × {`default`, `qfnia`}. Run one batch at a time. Wall time was 326 s and 268 s.

| m (clauses) | Z3 `unknown` | Seed-sensitive `sat` | `error` |
|---|---|---|---|
| 3 (`n4/`) | 11 | 12 | 0 |
| 4 (`n4_m4/`) | 7 | 14 | 1 |
| 5 (`n4_m5/`) | 6 | 13 | 0 |

**Takeaways**

- **More clauses did not make instances harder for Z3; if anything, the reverse.** The hypothesis that m = 3 leaves formulas under-constrained isn't supported at n = 4. With 100 per cell the difference between 11 and 6–7 is within noise, but there's no sign of improvement. More constraints probably give Z3 more to propagate.
- **Z3 4.16 crashed natively in the `qfnia` tactic** on two m = 4 instances (exit −6, abort; exit −11, segfault). A recheck turned `000056` into `unknown`, so that crash was nondeterministic. **`000068` crashes again reproducibly**: a candidate Z3 bug report. Its verdict stays `error`, which is never counted as unsolved.
- The generator's summary line used to count `error` verdicts as "Z3-solved". It now reports them separately.

---

## 2026-11-11 · Z3 on 800 synthetic benchmarks (n = 2–5)

**Setup:** 100 benchmarks for each preset (bounded, unbounded) and each number of variables n ∈ {2, 3, 4, 5}. All other knobs are at their defaults: m = 3 clauses, k = 1, d = 3, D = 3. Z3 4.16.0, 10 s per run, seeds 0–2 × {`default`, `qfnia`}. Every instance is kept (`--solved-fraction 1`). Seeds are 102–105 (bounded) and 202–205 (unbounded). Stored in `benchmarks/synth/<preset>/n<k>/`. Configurations ran one at a time on a 10-core Mac. Total wall time was about 18 min.

| Preset | n | Z3 `unknown` | Seed-sensitive `sat`¹ | Enumeration-easy / hard² | Wall time |
|---|---|---|---|---|---|
| bounded | 2 | 0 | 1 | 28 / 72 | 32 s |
| bounded | 3 | 1 | 2 | 21 / 79 | 71 s |
| bounded | 4 | 2 | 3 | — | 101 s |
| bounded | 5 | 0 | 7 | — | 107 s |
| unbounded | 2 | 1 | 3 | 9 / 91 | 64 s |
| unbounded | 3 | 8 | 7 | 11 / 89 | 210 s |
| unbounded | 4 | 11 | 12 | — | 269 s |
| unbounded | 5 | 7 | 10 | — | 223 s |
| **total** | | **30 / 800** | **45** | | **~18 min** |

¹ Z3 found `sat` with at least one run but not all, so the result depends on the seed or strategy.
² Search over |xᵢ| ≤ 20. For n ≥ 4 the box is too large and the instances are `unlabeled`.

No run crashed (no `error` verdicts). No `unsat` verdicts, as expected for planted instances.

**Observations**

- **Larger planted values are much harder for Z3:** 27 of the 30 `unknown`s are unbounded.
- **Hardness doesn't simply grow with n.** For unbounded, it peaks at n = 4 (11%) and drops at n = 5 (7%), and bounded n = 5 has none. A likely cause: m = 3 clauses stays fixed while n grows, so formulas with more variables are under-constrained and have many solutions. Scaling m with n (e.g. m ≈ n) is the obvious next knob to try.
- **Most "hard" instances are only hard for some seeds.** 45 instances are seed-sensitive `sat`, more than the 30 `unknown`s.

---

## 2026-11-11 · First end-to-end LLM test (single run)

**Setup**

| | |
|---|---|
| Benchmark | `benchmarks/synth/bounded/000013` (bounded preset, generator seed `1-158`) |
| Formula | 3 variables, 3 constraints, max degree 3 |
| Z3 | 4.16.0, 10 s per run, seeds 0–2 × {`default`, `qfnia`} |
| Enumeration | no solution with \|xᵢ\| ≤ 20 (68,921 points) → `enumeration-hard` |
| LLM | `deepseek-flash` (DeepSeek API), default settings |
| Prompt | `full_model/naive_v1`, sha256 `ca4896ea040656f0069f128901c7e7fa5677469104eb4a1fa7d4c8ac7ecc05b2` |

```
1. (x2 - x1 + x3 + 10)*x3 != -8*x1
2. div(x1*x2, 9) - (x3 - 2) = 2105
3. (x3 + x2)*(-2 - x3)*(x2 + 9 - div(x1, 8)) = 43056
```

**Outcome**

- **LLM:** answered `x1 = 90, x2 = 210, x3 = -3`. It **satisfies every constraint** when substituted, and it equals the planted model.
- **Cost:** 312 s wall time and about 55k completion tokens, mostly reasoning.
- **Z3:** **also solves it.** With seed 2, both strategies return `sat` in about 2 s with the same model. Seeds 0 and 1 time out at 10 s with both strategies. So the instance is seed-sensitive for Z3, not Z3-unsolved.

**Takeaways**

- The full pipeline works end to end: benchmark → prompt → LLM → parsed answer → check by substitution.
- A naive prompt was enough for the LLM to find a model with values outside the enumeration box. That's worth testing at scale.
- This is **not** a "LLM beats Z3" result: Z3 solved it in 2 s with one of its seeds, while the LLM took over 300 s.
- **A bug surfaced along the way.** The benchmark had first been recorded as Z3-`unknown` because of a bug in the runner. When Z3 found a model containing internal `div0`/`mod0` helper functions, the runner crashed reading the model and reported `error`, and the old verdict logic then counted the benchmark as `unknown`. Fixed in `solver.py`: only variables are read from models, and any crashed run now makes the verdict `error`, never `unknown`. `scripts/recheck_z3.py` re-checked the affected benchmarks: 3 of the 5 `-unknown` benchmarks were actually `sat` (`bounded/000013`, `unbounded/000014`, `unbounded/000015`). The remaining Z3-unsolved ones are `unbounded/000002-unknown` and `unbounded/000013-unknown`.

**Not saved:** the LLM's full reply and reasoning trace. Future experiment runs should store raw responses next to the results.
