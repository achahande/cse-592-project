# Revenge of the ~~Sith~~ Neural AI

**Reasoning LLMs find integer solutions where SMT solvers give up.**

Course project for **CSE 592: Foundations of Artificial Intelligence**, University of Michigan, Fall 2026.
**Team:** Amirali Ebrahimzadeh · Tianyiming Jing · Abhijeet Chahande

<p align="center">
  <img src="reports/poster/duel_white.svg" alt="Neural AI (reasoning LLMs, red saber) facing Symbolic AI (SAT/SMT solvers, blue saber)" width="420">
</p>

📄 **Poster:** [`reports/poster/poster.pdf`](reports/poster/poster.pdf) (30 × 40 in) · **Proposal:** [`CSE592_proposal_Guessing_the_Unguessab (2).pdf`](<CSE592_proposal_Guessing_the_Unguessab (2).pdf>) · **Milestone report:** [`reports/milestone/`](reports/milestone/) · **Full results log:** [`RESULTS.md`](RESULTS.md) · **Developer notes:** [`HANDOFF.md`](HANDOFF.md)

## In a nutshell

- **The problem.** Satisfiability of integer arithmetic sits at the heart of program verification and mathematics. With multiplication it is **undecidable** (Hilbert's tenth problem), so SMT solvers like Z3 and cvc5 often give up and answer `unknown`.
- **The question.** Where symbolic solvers give up, can neural AI help? We compare two reasoning LLMs, **Claude Opus 5.5** and **DeepSeek** (`deepseek-flash`), with **Z3 4.16** and **cvc5 1.4.2**.
- **The answer.** Yes. On 10 synthetic formulas Z3 couldn't solve, Claude solved 9 and DeepSeek 7, against 3 for Z3 and 0 for cvc5 under a matched time budget. On 10 SMT Competition problems Z3 can't solve, Claude solved 6, DeepSeek 4, Z3 2 and cvc5 1. **Every LLM answer was correct (16/16).**
- **Safe to use.** A satisfying assignment (a *model*) is checked exactly by substitution, so a wrong guess costs time, never correctness.

## Why this matters

Bounded model checking and symbolic execution turn a program's paths into SMT formulas:

- **`sat` means a bug.** The model is a concrete input that drives the program into the violation.
- **`unsat` means safety**, relative to the encoding.
- **`unknown` means nothing.** The verifier can neither report a bug nor claim safety.

An LLM that turns `unknown` into a checkable model turns "no information" into a found bug.

`unknown` doesn't mean a formula is hard. Example from our generator:

```
(x − z(y − z)) · (x − 3y − z − 5) = −377
```

Z3 returns `unknown` after 60 s. But 377 = 13 × 29, so the two factors must be a signed factor pair of −377. Once that split is asserted, Z3 finds `x = 5, y = 7, z = 8` in 0.03 s. This kind of algebraic insight is what a reasoning model can bring.

## What we did

### 1 · A synthetic benchmark generator

[`src/niabench/`](src/niabench/) generates **unlimited non-linear integer arithmetic benchmarks with known solutions**, at any size and difficulty:

1. Fix a hidden assignment σ, with magnitudes sampled log-uniformly over 1–10⁴.
2. Build random formulas from a quantifier-free grammar (`+ − × ÷ mod`, comparisons, `∧ ∨ → ¬`) and pin each term to its value under σ, so every formula is satisfiable by construction.
3. Keep a formula only if Z3 returns `unknown` across several random seeds and two configurations.

This gives a test that **AI has never seen**: these instances don't exist anywhere online, so success means reasoning, not recall. Each comes with a correct answer, which also makes the generator useful for SMT solver testing.

### 2 · SMT Competition benchmarks

We indexed every SMT-LIB `QF_NIA` instance with its SMT-COMP history (2022–2026) in [`benchmarks/smtcomp/`](benchmarks/smtcomp/). 189 satisfiable instances were never solved by any competition solver. 133 of these are famous number-theory problems (sums of three cubes, taxicab numbers, magic squares) whose answers are published, so we also built **disguised** copies: an invertible change of variables hides the original equation, which lets us tell recall from reasoning.

Some of the hardest problems look tiny: **x³ + y³ + z³ = 450** has 3 variables and one equation, yet Z3 gives up. We drew **10 problems Z3 still can't solve**:

- 4 sums of three cubes (disguised),
- 2 program-verification conditions (Ultimate Automizer),
- 2 termination proofs with 72–78 variables (VeryMax),
- 2 disguised cube equations that **no competition solver has ever solved**.

### 3 · A fair comparison

- **LLMs:** the same plain prompt for every formula, with **no code and no tools**. The raw SMT-LIB file is never shown; prompts are built from a readable rendering ([`prompts/`](prompts/)). Claude ran in the claude.ai app; DeepSeek through its API.
- **Solvers:** each got at least the LLM's time: 2 × 300 s runs plus 30 × 10 s runs with different random seeds ([`scripts/z3_budget.py`](scripts/z3_budget.py)).
- **Checking:** every answer was checked exactly by substitution ([`scripts/check_answer.py`](scripts/check_answer.py)).

## Results

### Synthetic benchmarks

<p align="center">
  <img src="reports/poster/bars_synthetic.svg" alt="Formulas solved out of 10: Claude Opus 5.5 9, DeepSeek 7, Z3 3, cvc5 0" width="560">
</p>

The solved sets nest: cvc5 ⊂ Z3 ⊂ DeepSeek ⊂ Claude.

### SMT Competition benchmarks

<p align="center">
  <img src="reports/poster/venn_smtcomp.svg" alt="Venn diagram of the 10 SMT-COMP formulas solved by Claude (6), DeepSeek (4), Z3 (2) and cvc5 (1)" width="720">
</p>

- **Claude (6)** solved everything any other method solved, plus SAS2012, a 72-variable termination problem on which Z3 answered `unknown` in all 32 runs. Claude built the termination argument by hand and read all 72 values off it.
- **Recall, not reasoning:** for k = 39 both LLMs quoted the published solution (117367, 134476, −159380), so we don't count it.
- **AI did more than find solutions.** On the two verification conditions (status *unknown*, never decided at the competition), both LLMs **proved that no solution exists**, for example because 6n⁵ + 15n⁴ + 10n³ + 29n is divisible by 30 for every n. We checked both proofs by hand. Z3 and cvc5 answered `unknown`.
- **Unsolved by all:** k = 786.

### Reasoning takes time

Median time per problem: **1.3 min for Claude** (longest 15.5 min) and **1.9 min for DeepSeek** (longest 5.4 min). Run-by-run details, prompts, transcripts and token counts are in [`results/`](results/) and [`RESULTS.md`](RESULTS.md).

## A New Hope: how to use this

1. Run the SMT solver with **several random seeds** (cheap). Even luck matters: Z3 solved some formulas with one seed and failed with another.
2. If every seed fails, **ask a reasoning AI** (expensive).
3. **Check the answer:** substitute the model (sat) or verify the argument (unsat).

It pays off for both satisfiable and unsatisfiable problems.

**Future work**

- Extend the method to theories that are decidable but slow (non-linear real arithmetic, bit-vectors) and to other undecidable ones (strings).
- Prompt the AI for a **Lean proof** of contradiction as its unsatisfiability verdict, so a machine can check it.
- **Scale up:** more server compute for SMT solving and more API credit for LLM runs, to test hundreds of formulas instead of 20.

The proposal also planned partial-assignment hints and fine-tuning a small open model; we did not get to those.

## Repository map

| Path | What's there |
|---|---|
| [`src/niabench/`](src/niabench/) | Python package: formula generator, SMT-LIB I/O, Z3/cvc5 runners, brute-force baseline, disguises, answer checking, LLM clients |
| [`scripts/`](scripts/) | Command-line entry points (generate, import, screen, run solvers, ask an LLM, check an answer) |
| [`benchmarks/synth/`](benchmarks/synth/) | Generated benchmarks; each folder has `formula.smt2`, a readable `formula.txt` and `meta.json` (hidden model, Z3 verdicts) |
| [`benchmarks/smtcomp/`](benchmarks/smtcomp/) | SMT-LIB `QF_NIA` instances with competition history, grouped into subsets, plus disguised copies |
| [`prompts/`](prompts/) | Versioned prompt templates |
| [`results/`](results/) | One folder per experiment: prompts, replies, reasoning traces, timings, verdicts |
| [`reports/poster/`](reports/poster/) | Poster source (`poster.html`), PDF and figures |
| [`reports/milestone/`](reports/milestone/) | Milestone report |
| [`tests/`](tests/) | pytest suite |

## Try it

```sh
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"      # niabench, z3-solver 4.16.0.0, pytest
pip install cvc5==1.4.2      # second solver, for the comparisons
pytest

# generate 10 formulas Z3 can't solve
python scripts/generate_synth.py --preset unbounded --count 10

# check an answer (for example an LLM reply with one "x1 = ..." line per variable)
python scripts/check_answer.py benchmarks/synth/unbounded/000002-unknown --from-file reply.txt
```

LLM calls need API keys in a git-ignored `.env` file; see [`HANDOFF.md`](HANDOFF.md#calling-llms) for providers, prompts and the full workflow.

## References

- Y. Matiyasevich, *Enumerable sets are Diophantine*, 1970.
- L. de Moura, N. Bjørner, *Z3: An efficient SMT solver*, TACAS 2008.
- H. Barbosa et al., *cvc5: A versatile and industrial-strength SMT solver*, TACAS 2022.
- C. Barrett, P. Fontaine, C. Tinelli, *The SMT-LIB Standard: Version 2.7*, 2025.
- A. R. Booker, *Cracking the problem with 33*, Research in Number Theory 5:26, 2019.
- K. Lv et al., *LLM-guided quantified SMT solving over uninterpreted functions*, AAAI 2026.
- C. Brix et al., *Using GPUs and LLMs can be satisfying for nonlinear real arithmetic problems*, VerifAI @ ICLR 2025.
- E. Lipparini et al., *Boosting MCSat modulo nonlinear integer arithmetic via local search*, CADE 2025.
- D. Selsam et al., *Learning a SAT solver from single-bit supervision*, ICLR 2019.
