# Handoff

Notes for anyone picking up the project. For the project overview, see [`README.md`](README.md).

## Status

- The proposal is written and in the repo.
- Environment: Z3 4.16.0; the `z3-solver==4.16.0.0` pin is in `requirements.txt` and `pyproject.toml`.
- **The synthetic benchmark generator is implemented and tested** (the `niabench` package, see below). It generates formulas, filters them with Z3, labels them by enumeration and saves them.
- **Open issue: the yield is low.** In a smoke test with the default knobs and a 5 s timeout, about 1 in 30–40 candidates came back `unknown`, for both presets. Tuning the knobs to raise that rate is the next step.

## Repository layout

```
src/niabench/          Python package (benchmark generation)
  formula.py           formula AST: evaluation, SMT-LIB / infix / Python rendering
  config.py            generator knobs (GenConfig) and the bounded/unbounded presets
  sampling.py          sampling the hidden assignment σ and random terms
  generator.py         building clauses and formulas that σ satisfies
  smtlib.py            SMT-LIB 2 serialization
  solver.py            running Z3 (seeds × strategies, each in its own process with a hard deadline)
  enumeration.py       bounded brute-force search (stratification and baseline)
  storage.py           on-disk benchmark folders
  pipeline.py          generate → filter → stratify → save
scripts/
  generate_synth.py    command-line entry point
tests/                 pytest suite
benchmarks/synth/      generated benchmarks: bounded/ and unbounded/
```

## Setup

```sh
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"     # installs niabench, z3-solver 4.16.0.0 and pytest
pytest                      # runs the test suite (should all pass)
```

## Generating benchmarks

```sh
python scripts/generate_synth.py --preset bounded   --count 50
python scripts/generate_synth.py --preset unbounded --count 50 --timeout 30
python scripts/generate_synth.py --help             # all options
```

- Output goes to `benchmarks/synth/<preset>/` unless `--out` is given. Ids continue from the largest existing folder number, so repeated runs append.
- Any knob can be overridden on the command line, e.g. `-n 4 -m 2 -D 4`.
- By default only Z3-unsolved (`unknown`) formulas are kept. `--solved-fraction p` also keeps each Z3-solved formula with probability p. Use `1` to keep everything, which is useful for measuring `unknown` rates when tuning knobs, or a small value to get solved controls. Solved and unsolved benchmarks share the same folder, and `z3_verdict` in `meta.json` tells them apart.
- Runs are reproducible: candidate i uses the seed `"<--seed>-<i>"`.
- Cost: each candidate takes up to `timeout + 5` seconds, since all seed × strategy runs happen in parallel. Candidates themselves run one after another.

## Benchmark format

Each benchmark has its own folder, named by a zero-padded id. Folders of Z3-unsolved benchmarks get an `-unknown` suffix:

```
benchmarks/synth/bounded/000001/            Z3 solved it
benchmarks/synth/bounded/000013-unknown/    Z3 returned unknown on every run
  formula.smt2    the benchmark (QF_NIA, one assert per clause, :status sat)
  meta.json       everything else
```

List the unsolved ones with `ls -d benchmarks/synth/*/*-unknown`. Ids are unique within a preset whether or not there's a tag.

`meta.json` fields:

| Field | Contents |
|---|---|
| `id` | Folder id. |
| `ground_truth` | Always `"sat"`: satisfiable by construction. |
| `z3_verdict` | Z3's aggregate verdict over all runs: `sat` if any run solved it, `unknown` if none did (`unsat` would indicate a bug). |
| `z3_timeout_s` | Per-run Z3 timeout in seconds. `unknown` only means "not solved within this budget" (each run's `reason` is usually `"timeout"`, or `"killed"` if the hard deadline fired). |
| `planted_model` | The hidden assignment σ. **Never show this to the LLM.** |
| `generator` | Package version, the candidate's seed and the full knob configuration. |
| `formula` | Number of variables and clauses, maximum degree, and the clauses in infix notation (for LLM prompts). |
| `z3` | Z3 version, timeout, the aggregate `verdict` (`sat` / `unsat` / `unknown`) and every run (strategy, seed, result, time, `reason_unknown`, model if `sat`). |
| `enumeration` | Search bound, points checked, any solution found, and the `stratum`. |

## How generation works

**Grammar.** Each formula is a conjunction of clauses, which makes it easy to guarantee σ satisfies it.

```
φ ::= C₁ ∧ … ∧ Cₘ
C ::= L₁ ∨ … ∨ Lₖ                         at least one literal is true under σ
L ::= A | ¬A
A ::= T = T | T ≠ T | T < T | T ≤ T
T ::= c | x | c·T | T + T | T − T | T × T | div(T, c) | mod(T, c)    (c ≠ 0 for div and mod)
```

`div` and `mod` follow SMT-LIB (Euclidean) semantics, and the divisor is always a non-zero constant. Implication, `true` and `false` are left out because they add nothing.

**Algorithm, for each candidate:**
1. **Sample σ.** Each value is round(10^U) with U uniform on [0, E], with a random sign. The bounded preset rejects values with |x| > 1000. The bound only affects sampling and is never asserted in the formula, so the problem stays undecidable NIA.
2. **Sample terms** top-down to depth d, with rejection until the degree is at most D.
3. **Plant atoms.**
   - Equality: `t = eval_σ(t)`, shifted by a constant when the atom must be false.
   - Comparison: a relation chosen to have the required truth value under σ.
   - Literals are negated with some probability, with the atom's truth flipped to match.
4. **Build clauses.** Each clause has 1–k literals: one true under σ, the rest random. Then conjoin the m clauses.
5. **Filter.** Run Z3 for every seed × strategy (`default` and the `qfnia` tactic) and keep the formula only if no run decides it.
6. **Stratify.** Search |xᵢ| ≤ B (default 20), smallest values first. If a solution is found, the formula is `enumeration-easy`. If the whole box has no solution, it's `enumeration-hard`. If the box is larger than `--enum-max-points`, it's left `unlabeled`.
7. **Save** the folder.

**Knobs** (`GenConfig` in `config.py`):

| Knob | Flag | Meaning |
|---|---|---|
| n | `-n` | number of integer variables |
| m | `-m` | number of clauses ANDed together |
| k | `-k` | maximum literals per clause (1 = plain conjunction) |
| d | `-d` | maximum term depth |
| D | `-D` | maximum polynomial degree of a term |
| E | `-E` | planted magnitudes up to 10^E |
| — | `--value-bound` | reject planted values above this bound |
| — | `--min-degree` | minimum degree of each equality's term (default 2, keeps equalities non-linear) |
| — | `--eq-fraction` | share of literals whose atom is an equality |

**Presets:** `bounded` (E = 3, \|x\| ≤ 1000) and `unbounded` (E = 8, values up to 10⁸). Both default to n = 3, m = 3, k = 1, d = 3, D = 3.

## Next steps

1. **Tune for `unknown` yield.** Use `--keep all` with a short timeout to sweep n, m, D and the equality fraction, then pick settings with a reasonable `unknown` rate. Equalities drive the hardness. Too few leave many solutions, and too many let Z3 propagate its way to the answer.
2. **Generator improvements to consider:**
   - fold constant subterms such as `(8 * 5)`;
   - drop formulas that Z3's `simplify` makes trivial;
   - run candidates in parallel.
3. **Build the SMT-COMP `QF_NIA` set** (see the TA feedback below).
4. **Write the LLM harness:** prompt with the infix form, parse σ, check it, and add the RQ2 refine loop.

## Feedback from the course TA

> Interesting project! For good problem instances, you can also look at SMT Competition instances - https://smt-comp.github.io/2026/ from the past several years. These would also give you a way to compare to solvers in the competitions, and solving instances they couldn't solve would be a quite interesting result.

**Action: add real-world benchmarks from SMT-COMP alongside our synthetic ones.**
- Collect `QF_NIA` instances from the last several years of [SMT-COMP](https://smt-comp.github.io/2026/), drawn from SMT-LIB.
- Use the published competition results to find instances that no competing solver solved, or that are marked `unknown`. These are the headline targets: an LLM-found model for one of them can be checked by substitution, and it would be a notable result.
- Compare against the competition solvers' published results, not only against Z3.
- These instances usually have no known model, so only successes can be counted. Report them separately from the synthetic split (dataset (b) in the proposal).

## Key related work

### 1. LLM-Guided Quantified SMT Solving over Uninterpreted Functions (AquaForte)

Lv, Dong, Han, Jia, Ma, Zhang. arXiv:2601.04675, January 2026. [arXiv](https://arxiv.org/abs/2601.04675)

**What it does.**
- Targets quantified formulas with uninterpreted functions (SMT-LIB `UFNIRA`, `UFLRA`).
- An LLM proposes concrete definitions for the functions (polynomials, piecewise functions and so on) as JSON.
- The definitions are substituted into the formula and a standard solver checks the result.
  - `sat`: the problem is solved.
  - `unsat`: that definition is excluded with a clause and the loop repeats.
- The base solver (Z3 or CVC5) then runs with the learned exclusions, so completeness is kept.

**Results.**
- On 1,481 instances with a 24 s timeout, Z3 goes from 436 solved to 785 with GPT-4.1, or 831 with Claude-4-Sonnet. CVC5 goes from 226 to 641.
- Nearly all of the gain is on satisfiable instances.
- Refinement stops improving after about 5–7 rounds.
- LLM time (about 7.6 s on average) is left out of their timings.

**What we take from it.**
- "Guess, then verify" is sound: a wrong guess costs time, never correctness, and exclusion clauses turn a wrong guess into progress. This matches our RQ2 refine loop.
- LLMs help most on satisfiable instances, where a solver has to construct a witness.
- We should count LLM time in our results. Reviewers will ask about it.

**How we differ.** AquaForte guesses *function definitions* for quantified formulas. We guess *integer models* for quantifier-free NIA, where checking is plain evaluation. We also use generated benchmarks with known answers and hardness strata, plus fine-tuning (RQ3).

### 2. Validating SMT Solvers via Semantic Fusion (YinYang)

Winterer, Zhang, Su. PLDI 2020. [Paper](https://testsmt.github.io/papers/winterer-zhang-su-pldi20.pdf)

**What it does.**
- Generates formulas whose satisfiability is known in advance, in order to test solvers.
  - Two satisfiable formulas (variables renamed apart) are conjoined, giving a satisfiable formula.
  - Two unsatisfiable formulas are disjoined, giving an unsatisfiable formula.
- Fusion step: introduce z = f(x, y), then replace some occurrences of x with an inversion expression r_x(y, z). The result is equivalent, but the variables are entangled.
- If a solver's answer contradicts the known status, or a returned model doesn't satisfy the formula, that's a bug.
- Found 45 confirmed bugs in Z3 and CVC4, 29 of them soundness bugs.

**What we take from it.**
- Generating formulas with known status is cheap and scales. For satisfiable fusions the model is known too: combine the two models and set z = f(x, y).
- Fusion makes hard instances out of easy ones, and the difficulty can be controlled.

**How we use it.** Our generator follows the known-model idea but repurposes it. Prior work uses `unknown`/wrong answers to report solver bugs. We use Z3's `unknown` to mine training and evaluation data. Fusion is also a possible second generator for producing harder instances with known models.
