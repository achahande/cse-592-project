# Guessing the Unguessable: LLM Model Finding for Undecidable Integer Arithmetic

Course project for **CSE 592: Foundations of Artificial Intelligence** (University of Michigan).

**Team:** Amirali Ebrahimzadeh (`amiralie`) · Tianyiming Jing (`tijing`) · Abhijeet Chahande (`chahande`)

The full proposal is in [`CSE592_proposal_Guessing_the_Unguessab (2).pdf`](<CSE592_proposal_Guessing_the_Unguessab (2).pdf>). See [`HANDOFF.md`](HANDOFF.md) for related work and project status.

## Motivation

Integer and real arithmetic constraints are central to program verification. Bounded model checking and symbolic execution encode a program's execution paths as SMT formulas over these theories:

- **`sat` means a bug.** A satisfying assignment is a concrete input that drives the program along a violating path, a ready-made bug trace.
- **`unsat` means safety.** A genuine `unsat` verdict proves no violation exists, relative to the encoding (the paths covered, the loop bounds, and how machine integers are modelled).
- **`unknown` means nothing.** The verifier can neither report a bug nor claim safety.

LLM guessing, or LLM-assisted solving, can turn some `unknown` results into `sat` with a checkable model, which is a found bug. It may also help reach genuine `unsat` verdicts (see the research ideas in [`HANDOFF.md`](HANDOFF.md)).

## The problem

SMT solvers such as Z3 are used for program verification, symbolic execution and compiler optimization. Their guarantees end at undecidable theories. **Non-linear integer arithmetic (NIA)** is one of these: whether a polynomial equation has an integer solution is Hilbert's Tenth Problem, which Matiyasevich proved unsolvable. Z3 is therefore incomplete on NIA and often gives up with `unknown`.

`unknown` doesn't mean the formula is hard. A satisfiable formula can have a solution that Z3's heuristics never reach but that a person can spot from its algebraic shape. Example from our generator:

```
(x − z(y − z)) · (x − 3y − z − 5) = −377
```

Z3 returns `unknown` after 60 s. But 377 = 13 × 29, so the two factors must be a signed factor pair of −377. Once that split is asserted, Z3 finds `x = 5, y = 7, z = 8` in 0.03 s. Fixing just `z = 8` also lets Z3 answer `sat` in about 0.1 s.

**Task.** Input: a quantifier-free NIA formula φ on which Z3 returns `unknown`. Output: an integer assignment σ. Any guess can be checked exactly by substituting it into φ, so the LLM can't produce a false positive. A wrong guess only costs time.

## Research questions

- **RQ1:** Can an LLM guess complete satisfying assignments for NIA formulas on which Z3 returns `unknown`?
- **RQ2:** Can an LLM guess *partial* assignments that let Z3 reach `sat`? Does a refine loop (assert ¬P after a refuted guess, then ask again) beat a single attempt?
- **RQ3:** Does fine-tuning (e.g. Qwen3-8B) improve RQ1 and RQ2 over prompting alone?

## Approach

1. **Benchmark generation.** Fix a hidden assignment σ with magnitudes sampled log-uniformly over 1–10⁴. Generate random formulas from a quantifier-free NIA grammar (`+ − × ÷ mod`, comparisons, `∧ ∨ → ¬`). Pin each term to its value under σ, so every formula is satisfiable by construction.
2. **Filtering.** Keep a formula only if Z3 returns `unknown` across several random seeds and both solver configurations (default and `QF_NIA`).
3. **Stratification.** Label each instance *enumeration-easy* or *enumeration-hard* by running a bounded search for any solution with |xᵢ| ≤ B.
4. **Evaluation.** Use a held-out split of the synthetic set, plus real SMT-LIB `QF_NIA` benchmarks with their SMT-COMP history (`benchmarks/smtcomp/`), including instances no competition solver solved. Metrics are *solve rate* (RQ1) and *assist rate* (RQ2), reported per stratum. Refuted guesses are reported separately.
5. **Baselines.** Bounded enumeration, Z3 with a longer timeout and other tactics, and a pre-trained LLM prompted zero-shot and few-shot.

## Results so far

See [`RESULTS.md`](RESULTS.md) for the full log.

- **SMT-COMP set (no LLM yet):** 189 `QF_NIA` instances with status sat were never solved by any SMT-COMP solver in 2022–2026; 133 of them are famous number-theory problems (sums of three cubes, taxicab numbers, magic squares) whose answers are published, so we also built disguised copies to tell recall from reasoning. On sums of three cubes that competitors did solve, brute force finds 98/100 while Z3 4.16 finds 24/100. Among real-world VeryMax instances, 46 have a known solution but defeat Z3 in all six runs.
- **First end-to-end test (one run):** with a naive prompt, `deepseek-flash` found a correct model for a 3-variable, degree-3 benchmark, x1 = 90, x2 = 210, x3 = −3, where brute-force search up to |xᵢ| ≤ 20 finds nothing. It took 312 s. Z3 solves the same benchmark in about 2 s with one of its three random seeds and times out with the other two, so this isn't yet a case of the LLM beating Z3.

## Setup

- Z3 version **4.16.0** (Python bindings: `z3-solver==4.16.0.0`)
- cvc5 version **1.4.2** (Python bindings: `cvc5==1.4.2`), the second solver for comparisons

```sh
pip install -r requirements.txt
```
