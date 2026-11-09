# Handoff

Notes for anyone picking up the project. For the project overview, see [`README.md`](README.md).

## Status

- The proposal is written and in the repo.
- Environment: Z3 4.16.0; `requirements.txt` pins `z3-solver==4.16.0.0`.
- No code yet. Next up is the benchmark generator, then filtering instances Z3 can't solve.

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
