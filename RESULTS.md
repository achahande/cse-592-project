# Results log

A running record of experiments, newest first. Each entry gives enough detail to reproduce it: benchmark, solver settings, model, prompt (name and sha256), outcome and cost. Single runs are anecdotes, not findings, and are labelled as such.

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
