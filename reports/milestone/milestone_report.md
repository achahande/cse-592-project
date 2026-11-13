---
title: "Guessing the Unguessable: LLM Model Finding for Undecidable Integer Arithmetic"
subtitle: "CSE 592 Project Milestone Report"
geometry: margin=0.8in
fontsize: 10pt
header-includes:
  - \usepackage{booktabs}
  - \setlength{\parskip}{3pt}
  - \usepackage{titlesec}
  - \titlespacing*{\section}{0pt}{6pt}{2pt}
  - \titlespacing*{\subsection}{0pt}{4pt}{1pt}
  - \pagenumbering{arabic}
---

# Group

Amirali Ebrahimzadeh (66035475, amiralie) · Tianyiming Jing (53247842, tijing) · Abhijeet Chahande (60772113, chahande). No changes to the group.

# Problem motivation and description

**Motivation.** SMT solvers decide whether logical formulas over arithmetic have a solution (a *model*). They underpin program verification and symbolic execution. In bounded model checking, a model of the verification condition is a concrete input that triggers a bug. *Non-linear integer arithmetic* (QF_NIA: quantifier-free formulas with +, −, ×, div, mod over the integers) is undecidable (Hilbert's tenth problem, Matiyasevich [1]). Solvers such as Z3 [2] are therefore incomplete on it and often answer `unknown`, which tells the user nothing. But `unknown` does not mean hard. A satisfiable formula can have a solution that a solver's heuristics never reach yet that is guessable from its algebraic shape. LLMs are a natural source of such guesses. Any guess can be checked exactly by substitution, so an LLM can waste time but can never produce a false positive. The open questions are whether LLMs find models solvers miss (RQ1), whether a partial guess unlocks the solver (RQ2), whether fine-tuning helps (RQ3), and whether a success comes from reasoning or from recalling a published answer.

**Problem statement.** *Input:* a QF_NIA formula (SMT-LIB text, shown to the LLM as numbered infix constraints over variables x1, …, xn) on which Z3 returns `unknown`. *Output (RQ1):* an integer value for every variable; it counts as solved if every constraint holds. *Output (RQ2):* a value for one variable of the LLM's choice; we add it as a constraint, rerun Z3, and count it as assisted only if Z3 then returns `sat`. A refuted guess (`unsat`) is reported separately. *Example* (a generated benchmark and our versioned prompt `full_model/naive_v1`). The prompt asks for "integer values for the variables x1, x2, x3 that satisfy every constraint below", lists

```
1. (x2 - x1 + x3 + 10)*x3 != -8*x1
2. div(x1*x2, 9) - (x3 - 2) = 2105
3. (x3 + x2)*(-2 - x3)*(x2 + 9 - div(x1, 8)) = 43056
```

plus a note on Euclidean `div`/`mod`, and requires the reply to end with lines `x1 = <integer>`. Expected response: free-form reasoning, then `x1 = 90`, `x2 = 210`, `x3 = -3`, which our checker verifies.

# Related work

**GANRA** [4] combines GPU gradient descent with an LLM to find models of non-linear *real* arithmetic, which is decidable; we target integers, where the problem is undecidable and continuous optimization does not directly apply. **AquaForte** [5] has an LLM propose definitions of uninterpreted functions in *quantified* formulas, checks them with a solver and excludes refuted ones; with Z3 it raises solved instances from 436 to 785 of 1,481, almost all satisfiable. We use the same guess-then-verify pattern, but guess *integer models* of quantifier-free NIA, where checking is plain evaluation, and our refine loop (assert ¬guess) is its counterpart. **Local search for MCSat on NIA** [6] is the strongest non-LLM search-based competitor and a planned baseline. **YinYang / semantic fusion** [7] builds formulas whose satisfiability is known in advance in order to find solver bugs; our generator reuses the known-model idea, but uses Z3's `unknown` to mine evaluation data rather than to report bugs. **NeuroSAT** [8] learned to predict satisfying assignments for propositional SAT; we study pretrained LLMs on undecidable arithmetic instead. **Solver-hard is not model-hard** [9] reports that solver difficulty and LLM difficulty are largely decoupled on constraint problems, which is the premise we test on NIA with exact checking. Finally, the **SMT-COMP results** [10] give a per-instance record of what state-of-the-art solvers failed on, which we use as a much stronger reference point than Z3 alone.

# Method

**Terms.** A *model* is an assignment satisfying every constraint. A *planted model* is a hidden assignment a formula is built to satisfy. A Z3 *run* is one strategy (`default` or the `qfnia` tactic) with one random seed. We call an instance Z3-`unknown` only if all 6 runs (3 seeds × 2 strategies, 10 s each, hard deadline) fail.

**Synthetic benchmarks.** We sample a planted model with log-uniform magnitudes (|x| ≤ 10³ or ≤ $10^8$), then build random clauses that it satisfies (equalities t = value(t), comparisons, negations). Products are kept factored, since structure such as (a − b)(c − d) = k is what makes a model guessable. We keep formulas Z3 cannot decide and label each *enumeration-easy* or *-hard* by searching all $|x_i|$ ≤ 20.

**SMT-COMP benchmarks.** We joined the SMT-LIB 2025 `QF_NIA` release (25,452 instances) with every SMT-COMP single-query result from 2022–2026 (20-minute limit). This classifies each instance, for example *never decided by any competition solver, but with status sat*. From this we built seven subsets (Table 1). Two tools make the comparison honest:

- **Disguise.** We substitute x = M·y with M a random integer matrix whose inverse is also integer, then expand every term. Solutions map one-to-one and remain exactly checkable, but `x^3 + y^3 + z^3 = 42` becomes a 10-term cubic that is no longer recognisable. If an LLM solves the original but not the disguise, that is recall rather than reasoning.
- **Vectorized brute force.** A numpy search of all $|x_i|$ ≤ B (B up to 1000, about $8\cdot 10^9$ points), the "dumb guesser" baseline from our proposal.

**LLM pipeline.** Versioned prompt templates (each result records the template's sha256), clients for DeepSeek and Gemini (recording latency and token counts), a parser for `name = value` lines, and a checker that evaluates our own formulas directly and other SMT-LIB files through Z3 (renamed variables, `let`, `ite`, Booleans).

# Preliminary evaluation

**Datasets.** (i) 800 synthetic formulas (n = 2–5, 100 per preset per n), kept whether or not Z3 solves them, to measure difficulty rates. (ii) The SMT-COMP subsets in Table 1.

**Metrics.** Solve rate (RQ1) and assist rate (RQ2), each reported per subset and stratum, with refuted guesses counted separately and LLM time and tokens recorded. Baselines: Z3 (6 runs), brute force at a matched bound, and the competition record.

**Results so far (no large LLM runs yet).** *Synthetic:* only 30/800 formulas are Z3-`unknown` (27 of them with planted values up to $10^8$). Another 45 are *seed-sensitive*: solved by some runs but not others. *SMT-COMP* (Table 1): on sums of three cubes some competitor solved, brute force finds 98/100 while Z3 finds 24/100, so on this family an LLM must beat brute force, not Z3. The 97 never-solved cube instances have no solution with all $|x_i|$ ≤ 300; their published solutions have up to 17 digits. Z3's successes depend on form and configuration: disguising changes *which* cube instances it solves (16 both, 8 original only, 11 disguised only), and on VeryMax one configuration solved 1 of 45 instances the others solved. *real-verymax* gives 46 instances with a known model that Z3 fails in all six runs.

| Subset | n | Description | Z3 sat | Brute force |
|:------------------|--:|:----------------------------------------------------|----:|:--------------|
| math-unsolved | 133 | never decided, status sat: 97 sums of three cubes, 9 taxicab, 27 magic squares | 0 | 0 (cubes, \|x\|≤300) |
| math-unsolved-disguised | 111 | the above with ≤ 30 variables, disguised | 0 | 0 |
| math-solved-cubes | 100 | sums of three cubes some competitor solved | 24 | 98 (\|x\|≤1000) |
| math-solved-cubes-disguised | 100 | the same, disguised | 27 | 99 |
| math-open | 45 | status unknown; incl. 7 open cube cases (k = 114, 390, …) | 0 | 0 |
| real-ultimate | 29 | program-verification conditions, never decided | 0 (1 unsat) | — |
| real-verymax | 237 | termination conditions, status sat, 45–120 vars | 191 | — |

Table 1: SMT-COMP subsets, Z3 4.16 (6 runs × 10 s) and brute force.

**Qualitative examples.** *Success:* on the synthetic formula in Section 2, `deepseek-flash` with the naive prompt answered `x1 = 90, x2 = 210, x3 = -3`. That is a correct model outside the $|x_i|$ ≤ 20 brute-force box, and it equals the planted model. It cost 312 s and about 55k (mostly reasoning) tokens, while Z3 solves the same formula in 2 s with one of its three seeds, so this is not yet a win over Z3. *Failure (of the pipeline, not the LLM):* this benchmark was first recorded as Z3-`unknown` because our runner crashed when reading models that contained Z3's internal `div0`/`mod0` functions and treated the crash as `unknown`. Three of five early "unknown" instances were mislabeled this way. It is fixed, and crashed runs are now reported as `error`, never as `unknown`. The lesson is that `unknown` labels must be checked as carefully as models.

# Completion plan

1. **Experiment harness** (next): batch runs over benchmarks × models × k samples; it parses answers, checks them, runs the RQ2 assisted Z3 call and the refine loop, and logs raw replies, latency and tokens.
2. **LLM runs**, first as a 5–10 instance pilot to measure cost, then: synthetic `unknown` and seed-sensitive instances; `math-unsolved` original vs. disguised (recall vs. reasoning); `math-solved-cubes` against brute force; `real-ultimate` and the 46 hard `real-verymax` instances in RQ2 single-variable mode. Two models: DeepSeek and Gemini (free tier).
3. **Baselines:** Z3 with longer timeouts on the instances it fails, the factor-split tactic suggested by our example (enumerating signed factor pairs of k for A·B = k), and a cross-check of the one `real-ultimate` unsat result with cvc5.
4. **Scope change:** the synthetic `unknown` yield (3.75%) is too low to reach 1,000 instances, so the SMT-COMP subsets become the main evaluation and the synthetic set a controlled complement. RQ3 (fine-tuning Qwen3-8B on Tinker or Great Lakes) is a stretch goal, attempted only if the RQ1/RQ2 runs finish with time to spare.

# References

[1] Y. Matiyasevich. Enumerable sets are Diophantine. *Soviet Math. Doklady*, 1970. [2] L. de Moura, N. Bjørner. Z3: An efficient SMT solver. *TACAS*, 2008. [3] C. Barrett, P. Fontaine, C. Tinelli. The SMT-LIB Standard v2.6, 2017; SMT-LIB 2025 release, zenodo.org/records/16740866. [4] C. Brix, J. Walczak, N. Lommen, T. Noll. Using GPUs and LLMs can be satisfying for nonlinear real arithmetic problems. *ICLR Workshop VerifAI*, 2025. [5] Lv, Dong, Han, Jia, Ma, Zhang. LLM-guided quantified SMT solving over uninterpreted functions. *AAAI*, 2026 (arXiv:2601.04675). [6] Boosting MCSat modulo nonlinear integer arithmetic via local search. arXiv:2503.01627, 2025. [7] D. Winterer, C. Zhang, Z. Su. Validating SMT solvers via semantic fusion. *PLDI*, 2020. [8] D. Selsam et al. Learning a SAT solver from single-bit supervision. *ICLR*, 2019. [9] Solver-hard is not model-hard: a hardness-controlled diagnostic for LLM constraint reasoning. arXiv:2607.17047, 2026. [10] SMT-COMP results data, github.com/SMT-COMP/smt-comp.github.io (2022–2026).
