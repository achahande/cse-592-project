# Results log

A running record of experiments, newest first. Each entry gives enough detail to reproduce it: benchmark, solver settings, model, prompt (name and sha256), outcome and cost. Single runs are anecdotes, not findings, and are labelled as such.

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
