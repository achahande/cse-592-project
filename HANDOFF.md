# Handoff

Notes for anyone picking up the project. For the project overview, see [`README.md`](README.md).

## Status

- The proposal is written and in the repo.
- Environment: Z3 4.16.0; the `z3-solver==4.16.0.0` pin is in `requirements.txt` and `pyproject.toml`.
- **The synthetic benchmark generator is implemented and tested** (the `niabench` package, see below). It generates formulas, filters them with Z3, labels them by enumeration and saves them.
- **The SMT-COMP `QF_NIA` set is built** (`benchmarks/smtcomp/`, see [SMT-COMP benchmarks](#smt-comp-benchmarks)): an index of all 25,452 instances with their 2022–2026 competition history, and seven subsets with Z3 4.16 verdicts. The MathProblems subsets also have a brute-force baseline and disguised copies.
- **Answers can be checked** against any benchmark with `scripts/check_answer.py` (Z3 for files outside our own fragment).
- **Open issue: the yield is low.** In a smoke test with the default knobs and a 5 s timeout, about 1 in 30–40 candidates came back `unknown`, for both presets. Tuning the knobs to raise that rate is the next step.

## Immediate TODO

1. **Done: real-world benchmark set from SMT-COMP.** See [SMT-COMP benchmarks](#smt-comp-benchmarks).
2. **Generate 1000 Z3-`unknown` synthetic benchmarks for initial LLM testing,** spread over 2–10 variables (`-n 2` … `-n 10`).
   - Include a share of Z3-solved ones as controls (`--solved-fraction`).
   - **Cost:** at a yield of about 1 in 8 (unbounded preset, 10 s timeout), this is roughly 8000 candidates. The pipeline currently runs one candidate at a time, so this needs hours. Running candidates in parallel first would help.
   - **Larger n:** for n ≥ 4, the enumeration box (41ⁿ points) exceeds the default limit and the stratum will be `unlabeled`. Use a smaller `--enum-bound` there.
3. **Test LLMs on the synthetic benchmarks,** preferably 2 or more models, on both `unknown` and solved instances.
   - Start with a simple, naive prompt: the contents of `formula.txt` plus "give integer values for the variables that satisfy every constraint", with a fixed output format such as `x1 = …`.
   - Parse the answer, check it by substitution (`Formula.evaluate`), and record the solve rate per model and per Z3 verdict. Better prompts (e.g. factorization hints, idea 1) come after this baseline.

## Repository layout

```
src/niabench/          Python package (benchmark generation)
  formula.py           formula AST: evaluation, SMT-LIB and Python rendering
  simplify.py          structure-preserving arithmetic simplification
  readable.py          readable infix rendering (formula.txt, LLM prompts)
  config.py            generator knobs (GenConfig) and the bounded/unbounded presets
  sampling.py          sampling the hidden assignment σ and random terms
  generator.py         building clauses and formulas that σ satisfies
  smtlib.py            SMT-LIB 2 writer and parser (for the fragment we generate)
  solver.py            running Z3 (seeds × strategies, each in its own process with a hard deadline)
  enumeration.py       bounded brute-force search (stratification and baseline)
  storage.py           on-disk benchmark folders
  pipeline.py          generate → filter → stratify → save
  smtcomp.py           SMT-COMP results + SMT-LIB benchmark list + archive sizes → index, tiers
  smtcomp_import.py    named subsets; import instances from the archive into the folder format
  screen.py            quick parallel Z3 screen (one run per instance)
  disguise.py          invertible integer change of variables + expansion (recall vs. reasoning)
  fast_enumeration.py  vectorized brute-force baseline (numpy)
  z3_formula.py        read, rename, render and check formulas outside our fragment, via Z3
  answers.py           check an answer against any benchmark; parse `name = value` replies
  llm/                 LLM clients (provider-agnostic LLMResponse)
    base.py            Message, LLMResponse, LLMError
    env.py             .env loading (API keys)
    openai_compat.py   stdlib client for OpenAI-compatible /chat/completions, with retries
    deepseek.py        call_deepseek(), deepseek_client()
    gemini.py          call_gemini(), gemini_client()
    prompts.py         load prompt templates and fill them from a benchmark
prompts/               versioned prompt templates (see prompts/README.md)
scripts/
  generate_synth.py    command-line entry point for generation
  render_readable.py   (re)write formula.txt for existing benchmarks
  ask_llm.py           send a prompt (or a file) to an LLM and print the reply
  recheck_z3.py        run Z3 on unchecked or crashed benchmarks; set verdicts and -unknown tags
  index_smtcomp.py     build benchmarks/smtcomp/index.csv
  import_smtcomp.py    import a subset into benchmarks/smtcomp/<subset>/
  screen_z3.py         screen a pool of instances (benchmarks/smtcomp/screen-z3.csv)
  disguise_benchmarks.py  write disguised copies of a subset
  enumerate_baseline.py   run the brute-force baseline, store it in meta.json
  check_answer.py      does an answer satisfy every constraint?
tests/                 pytest suite
benchmarks/synth/      generated benchmarks: bounded/ and unbounded/
benchmarks/smtcomp/    SMT-LIB QF_NIA instances: index.csv, screen-z3.csv and one folder per subset
```

## Setup

```sh
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"     # installs niabench, z3-solver 4.16.0.0 and pytest
pytest                      # runs the test suite (should all pass)
```

## Calling LLMs

API keys go in `.env` at the repo root. It's git-ignored and must never be committed.

```sh
DEEPSEEK_API_KEY=sk-...
GEMINI_API_KEY=...
```

```sh
python scripts/ask_llm.py "What is 13 * 29?"
python scripts/ask_llm.py --file benchmarks/synth/unbounded/000002-unknown/formula.txt \
    --system "Find integer values satisfying every constraint. Answer as 'x1 = ...' lines."
python scripts/ask_llm.py --model deepseek-v4-pro --json "Hello"   # full response incl. usage
python scripts/ask_llm.py --provider gemini "What is 13 * 29?"
```

From Python:

```python
from niabench.llm import call_deepseek, call_gemini, deepseek_client, gemini_client
call_deepseek("prompt", system="...", temperature=0.0).text   # one-off call
call_gemini("prompt").text
client = deepseek_client("deepseek-flash")                     # reuse for many calls
client.complete(messages, max_tokens=4000)                     # -> LLMResponse
```

- **Models:**
  - DeepSeek: `deepseek-flash` (default) and `deepseek-v4-pro`.
  - Gemini: `gemini-3.5-flash` (default). `client.list_models()` lists everything your key can use.
- **Gemini free-tier limits (Nov 2026):**
  - `gemini-3.5-flash` works.
  - `gemini-3.8-flash` and `gemini-flash-latest` often return 503 ("high demand"). The client retries these automatically.
  - Pro models return 429 with a quota of 0, so they need billing enabled.
  - Free-tier rate limits will also constrain large experiment runs.
- **Response:** an `LLMResponse` with `text`, the `reasoning` trace when the model returns one, `usage` (token counts) and `latency_s`. Record latency, because LLM time counts in our results.
- **Hidden reasoning tokens:** `deepseek-flash` reasons before it answers, and those tokens count against `max_tokens`. In a test, 18 of 20 output tokens were reasoning. Don't set `max_tokens` low, or the answer gets cut off.
- **Prompts** live in `prompts/` as versioned templates: `full_model/naive_v1` guesses every variable, `single_variable/naive_v1` guesses one. Run one with `python scripts/ask_llm.py --prompt full_model/naive_v1 --benchmark <folder>`. See `prompts/README.md` for the format and versioning rules.
- **Results** are logged in [`RESULTS.md`](RESULTS.md), newest first, with the prompt sha256, model, cost and outcome.
- **Adding a provider:** write a module like `deepseek.py`. An OpenAI-compatible API needs only a base URL and a key name. Then register it in `PROVIDERS` in `scripts/ask_llm.py`.

## Generating benchmarks

```sh
python scripts/generate_synth.py --preset bounded   --count 50
python scripts/generate_synth.py --preset unbounded --count 50 --timeout 30
python scripts/generate_synth.py --help             # all options
```

- Output goes to `benchmarks/synth/<preset>/` unless `--out` is given. Ids continue from the largest existing folder number, so repeated runs append.
- Any knob can be overridden on the command line, e.g. `-n 4 -m 2 -D 4`.
- By default only Z3-unsolved (`unknown`) formulas are kept. `--solved-fraction p` also keeps each Z3-solved formula with probability p. Use `1` to keep everything, which is useful for measuring `unknown` rates when tuning knobs, or a small value to get solved controls. Solved and unsolved benchmarks share the same folder, and `z3_verdict` in `meta.json` tells them apart.
- Re-checking: `python scripts/recheck_z3.py` re-runs Z3, with each benchmark's original settings, on benchmarks that had a crashed run (`--all` re-checks every one). It updates `meta.json` and the `-unknown` tag.
- Readable versions: new benchmarks get `formula.txt` automatically. Run `python scripts/render_readable.py [paths]` to write it for older benchmarks or after changing the renderer.
- Runs are reproducible: candidate i uses the seed `"<--seed>-<i>"`.
- Cost: each candidate takes up to `timeout + 5` seconds, since all seed × strategy runs happen in parallel. Candidates themselves run one after another.

## Benchmark format

Each benchmark has its own folder, named by a zero-padded id. Folders of Z3-unsolved benchmarks get an `-unknown` suffix:

```
benchmarks/synth/bounded/000001/            Z3 solved it
benchmarks/synth/bounded/000013-unknown/    Z3 returned unknown on every run
  formula.smt2    the benchmark (QF_NIA, one assert per clause, :status sat)
  formula.txt     the same formula in readable infix form, one numbered constraint per clause
  meta.json       everything else
```

List the unsolved ones with `ls -d benchmarks/*/*/*-unknown benchmarks/synth/*/*/*-unknown` (the second pattern covers the `n<k>` subfolders). Ids are unique within a preset whether or not there's a tag.

`meta.json` fields:

| Field | Contents |
|---|---|
| `id` | Folder id. |
| `ground_truth` | Always `"sat"`: satisfiable by construction. |
| `z3_verdict` | Z3's aggregate verdict over all runs: `sat` if any run solved it. `error` if no run decided it and at least one crashed (never counted as unsolved). `unknown` if every run timed out. `unsat` would indicate a bug. |
| `z3_timeout_s` | Per-run Z3 timeout in seconds. `unknown` only means "not solved within this budget" (each run's `reason` is usually `"timeout"`, or `"killed"` if the hard deadline fired). |
| `planted_model` | The hidden assignment σ. **Never show this to the LLM.** |
| `generator` | Package version, the candidate's seed and the full knob configuration. |
| `formula` | Number of variables and clauses, maximum degree, and `readable`: the clauses as in `formula.txt`. |
| `z3` | Z3 version, timeout, the aggregate `verdict` (`sat` / `unsat` / `unknown`) and every run (strategy, seed, result, time, `reason_unknown`, model if `sat`). |
| `enumeration` | Search bound, points checked, any solution found, and the `stratum`. |

## SMT-COMP benchmarks

Real-world `QF_NIA` instances from SMT-LIB, each with its full SMT-COMP history, in `benchmarks/smtcomp/`. This answers the TA feedback below. Results are in [`RESULTS.md`](RESULTS.md).

### Sources

- **Instances:** `QF_NIA.tar.zst` from the [SMT-LIB 2025 release](https://zenodo.org/records/16740866) (191 MB, md5 `6a3ae3b7eb10688070c44922ccd940aa`, 25,452 instances, CC BY 4.0). Keep it **outside the repo**, e.g. `../data/QF_NIA.tar.zst`. Scripts read it as a stream and never unpack it.
- **Competition results:** `results-sq-{2022..2026}.json.gz` and `benchmarks-2026.json.gz` from the `data/` folder of [SMT-COMP/smt-comp.github.io](https://github.com/SMT-COMP/smt-comp.github.io) (**`master`** branch). Downloaded on first use into `data/smtcomp/`, which is git-ignored.
- **Extra packages:** `zstandard` and `numpy`, included in `pip install -e ".[dev]"`.

### How the set was built

```sh
python scripts/index_smtcomp.py --archive ../data/QF_NIA.tar.zst                     # benchmarks/smtcomp/index.csv
python scripts/import_smtcomp.py --archive ../data/QF_NIA.tar.zst --subset math-unsolved math-solved-cubes math-open
python scripts/recheck_z3.py benchmarks/smtcomp                                        # full Z3 check (~47 min)
python scripts/disguise_benchmarks.py benchmarks/smtcomp/math-unsolved --max-vars 30
python scripts/disguise_benchmarks.py benchmarks/smtcomp/math-solved-cubes --max-vars 30
python scripts/recheck_z3.py benchmarks/smtcomp/math-unsolved-disguised benchmarks/smtcomp/math-solved-cubes-disguised
python scripts/enumerate_baseline.py benchmarks/smtcomp/math-solved-cubes benchmarks/smtcomp/math-solved-cubes-disguised --bound 1000
python scripts/enumerate_baseline.py benchmarks/smtcomp/math-unsolved benchmarks/smtcomp/math-unsolved-disguised --bound 300
python scripts/enumerate_baseline.py benchmarks/smtcomp/math-open --bound 300
python scripts/screen_z3.py --archive ../data/QF_NIA.tar.zst --workers 12               # screen-z3.csv (~7 min)
python scripts/import_smtcomp.py --archive ../data/QF_NIA.tar.zst --subset real-ultimate real-verymax
python scripts/recheck_z3.py benchmarks/smtcomp/real-ultimate benchmarks/smtcomp/real-verymax
```

Times are from a 24-thread Windows laptop. Every Z3 check uses the same settings as the synthetic set: 10 s per run, seeds 0–2 × {`default`, `qfnia`}. Importing, disguising and indexing are reproducible: sampling is seeded and the change of variables depends only on the seed, subset and id.

### Index tiers

`benchmarks/smtcomp/index.csv` has one row per QF_NIA instance: SMT-LIB status, size, years run, attempts, solves, fastest solve and tier. Competition runs have a 20-minute limit.

| Tier | Meaning | QF_NIA |
|---|---|---|
| `unsolved-sat` | no competition solver ever decided it (2022–2026); status sat | 189 |
| `unsolved-unknown` | never decided; status unknown (may be unsat) | 2,664 |
| `unsolved-unsat` | never decided; status unsat (no model to find) | 208 |
| `solved-sat` | decided by at least one solver; status sat | 13,220 |
| `solved-other` | decided by at least one solver; status unsat or unknown | 6,976 |
| `not-run` | not run in any year 2022–2026 | 2,195 |

### Subsets

| Subset | n | What it is | Z3 4.16 | Brute force |
|---|---|---|---|---|
| `math-unsolved` | 133 | MathProblems, `unsolved-sat`: 97 sums of three cubes (x³+y³+z³ = k), 9 taxicab numbers, 27 magic/semi-magic squares of powers | 0 sat | none of the 97 cube instances has a solution with all \|xᵢ\| ≤ 300; the rest have too many variables |
| `math-unsolved-disguised` | 111 | the 111 of the above with ≤ 30 variables, disguised | 0 sat | as above |
| `math-solved-cubes` | 100 | seeded sample of the 643 `solved-sat` sums of three cubes | 24 sat | 98 within ±1000 |
| `math-solved-cubes-disguised` | 100 | the same, disguised | 27 sat | 99 within ±1000 |
| `math-open` | 45 | MathProblems, `unsolved-unknown`, incl. the 7 open sum-of-three-cubes cases below 1000 (114, 390, 627, 633, 732, 921, 975) | 0 sat | none within 300 for the 7; rest too large |
| `real-ultimate` | 29 | UltimateAutomizer verification conditions, `unsolved-unknown`, 3–6 variables, `div`/`mod`/`let` | 28 unknown, 1 unsat | — |
| `real-verymax` | 237 | VeryMax termination conditions, `solved-sat`, ≤ 20 KB, roughly 45–120 variables, that one screen run did not solve | 191 sat, **46 unknown** | — |

**Disguise** (`niabench.disguise`): the variables are replaced by x = M·y, with M a random integer matrix with integer inverse, and every term is expanded into monomials. Integer solutions map one-to-one, so answers stay exactly checkable and translate back with M, which is stored in `meta.json`. `x^3 + y^3 + z^3 = 42` becomes a 10-term cubic that no longer looks like a sum of three cubes. Comparing original and disguised separates **recalling a published solution** from **finding one**.

### Extra `meta.json` fields

There is no `planted_model`. `ground_truth` is the SMT-LIB `:status`, and `unknown` may also be unsat.

| Field | Contents |
|---|---|
| `subset` | Subset name, description and seed. |
| `source` | Release, logic, original path (e.g. `20220315-MathProblems/STC_0042.smt2`), family, size, sha256 of the original file, status, assertion count. |
| `competition` | Tier, attempts, solves, fastest solve, and every SMT-COMP run 2022–2026 (year, solver, result, wall time). |
| `formula` | Variable and constraint counts. For files read through Z3: `"parser": "z3"` and `variables`, the renaming from `formula.txt` names (x1, …) to the names in `formula.smt2`. |
| `disguise_of`, `disguise` | Disguised copies only: the original folder and the change of variables (`matrix`, `inverse`, variable names, seed). |
| `enumeration_baseline` | Brute force (`scripts/enumerate_baseline.py`): bound requested and reached, points checked, `complete`, solution, time. `complete: false` with `max_points: null` means the formula had too many variables to search further. |

### Checking answers

```sh
python scripts/check_answer.py benchmarks/smtcomp/math-solved-cubes/000001 x=1 y=1 z=2
python scripts/check_answer.py benchmarks/smtcomp/real-verymax/000002-unknown --from-file reply.txt
```

Use the variable names shown in `formula.txt`. The checker uses `Formula.evaluate` for formulas in our fragment and Z3 for the rest (`niabench.answers`). `--from-file` reads `name = value` lines, such as the end of an LLM reply.

### Caveats

- **Never show `formula.smt2` to an LLM.** It is the original file, and its header names the problem (e.g. "Sum of three cubes"). Prompts are built from the parsed formula (`prompt_for_benchmark`), and `formula.txt` has a neutral title.
- **Recall:** the `math-unsolved` answers are published results of large computer searches (k = 33 and 42 have 16–17-digit solutions). An LLM solving the original but not the disguised version is recall, not reasoning.
- **Z3's success here is fragile.** Of the cube instances, 16 are solved in both forms, 8 only in the original and 11 only disguised. On VeryMax, `default`/seed 0 solved 1 of 45 instances that every other configuration solved 21–31 of. Use all 6 runs, not one.
- **The screen is only a pre-filter** (one configuration). `real-verymax` contains everything it reported unknown, and the full check decides.
- **Brute-force boxes are in each form's own variables,** so original and disguised results are not directly comparable. For example, `math-solved-cubes/000032` has no solution within ±1000 in the original form but one in the disguised form.
- **`real-ultimate/000008` (`hard-ll.c_3`) is unsat in all 6 runs in under 0.01 s,** though every 2023–24 competitor timed out. Cross-check with cvc5 before claiming it.
- **Don't oversubscribe the CPU.** Each check runs 6 Z3 processes at once, and the screen runs `--workers` at once. With too few free cores, runs time out and get labelled unknown.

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
2. **Sample terms** top-down to depth d. **Simplify** each one by folding constants (`8*5` → `40`), dropping identities (`x+0`, `1*x`), putting the coefficient first and turning `+ -c` into `- c`. Products are *not* expanded, because factored structure such as `(a − b)(c − d) = k` is what makes a model guessable. Reject the term unless its simplified degree is between `min_degree` and D.
3. **Plant atoms.**
   - Equality: `t = eval_σ(t)`, shifted by a constant when the atom must be false.
   - Comparison: a relation chosen to have the required truth value under σ.
   - Literals are negated with some probability, with the atom's truth flipped to match.
4. **Build clauses.** Each clause has 1–k literals: one true under σ, the rest random. Then conjoin the m clauses.
5. **Filter.** Run Z3 for every seed × strategy (`default` and the `qfnia` tactic) and keep the formula only if no run decides it.
6. **Stratify.** Search |xᵢ| ≤ B (default 20), smallest values first. If a solution is found, the formula is `enumeration-easy`. If the whole box has no solution, it's `enumeration-hard`. If the box is larger than `--enum-max-points`, it's left `unlabeled`.
7. **Save** the folder: `formula.smt2`, `formula.txt` and `meta.json`.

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
   - drop formulas that Z3's `simplify` makes trivial;
   - run candidates in parallel.
3. **Done: build the SMT-COMP `QF_NIA` set.** See [SMT-COMP benchmarks](#smt-comp-benchmarks).
4. **Write the LLM harness:** prompt with the infix form, parse σ, check it, and add the RQ2 refine loop.

## Research ideas

### Idea 1: Give the LLM the factorization of every constant

**Idea.** In the pilot instance `(x − z(y−z))·(x − 3y − z − 5) = −377`, the whole key is that 377 = 13 × 29. So the prompt could list the prime factorization (and maybe the divisors) of every constant in the formula. More generally, the LLM will likely need substantial prompt engineering to guess well. Hints like this are one family of prompt variants to compare.

**Notes.**
- Factoring is cheap at our sizes: sympy factors numbers up to about 10²⁰ quickly.
- **Needed baseline:** the same hint can drive a non-LLM "factor-split" tactic. For an equality `A·B = k`, enumerate the signed factor pairs (a, b) of k, assert `A = a ∧ B = b`, and let Z3 solve each case. If factorization hints help the LLM, it has to beat this baseline to show the LLM is contributing more than the factoring.

### Idea 2: Extend to non-linear real arithmetic (NRA)

**Idea.** Many NRA models are algebraic numbers, e.g. √2 for `x^2 = 2`. An LLM can plausibly guess these.

**Notes.**
- **NRA is decidable** (Tarski), and Z3's `nlsat` is a complete decision procedure for `QF_NRA`. So the questions are about speed, not about solving the unsolvable. For example: given the same time budget, does LLM-assisted solving answer more instances, or faster, than Z3 alone? Complete procedures can take doubly exponential time, so Z3 still times out in practice and the comparison is meaningful.
- **Models are exact.** For `x^2 = 2`, Z3 returns the algebraic number `(root-obj (+ (^ x 2) (- 2)) 2)`, the second root of x² − 2, displayed as `1.4142135623?` in Python. Z3 uses rational sample points whenever it can. Irrational values come only from equalities.
- **Checking a guess.** SMT-LIB has no square-root literal, so a guess like √2 can't simply be substituted in. It has to be asserted as a defining constraint (`x*x = 2 ∧ x > 0`), which is the partial-guess (RQ2) mode. Rational guesses can still be checked by exact substitution.
- **Prior work:** GANRA (cited in the proposal) already combines GPU gradient descent with an LLM for NRA. An NRA extension has to position itself against it.

### Idea 3: An `unsat` after a guess is not always useless (unsat cores)

**Idea.** The proposal treats `unsat` after asserting a guess P as merely a refuted guess. But suppose Z3 returns `unsat` for φ ∧ P, and the **unsat core does not contain P**. Then the core lies entirely inside φ's own assertions, so **φ itself is unsat**. The guess didn't appear in the proof, but it may have steered Z3's search toward finding it. That turns an `unknown` into a genuine `unsat` verdict, which in verification means safety.

**Why it is sound.** An unsat core is a subset of the assertions that is unsat on its own. Z3's cores are sound (though not necessarily minimal). If the core is a subset of φ's assertions, φ is unsat.

**Caveats.**
- **P must be tracked.** Pass P to Z3 as assumptions (`solver.check(p1, p2, ...)`) or with `assert_and_track`, and track φ's assertions too. A plain `assert` gives no core information about P.
- **Only applies to formulas whose status is unknown.** Our synthetic instances are sat by construction, so this case can never happen for them. There, the proposal's view is correct: an `unsat` only refutes the guess. The idea matters for real-world instances (SMT-COMP `QF_NIA` with unknown status).
- **Partial cores give stronger lemmas.** If the core contains only some of P's literals (say, the guess for x but not for y), add ¬(those literals) instead of ¬P. That rules out more of the search space in the RQ2 refine loop.
- **Report it separately.** Count these as `unsat` verdicts obtained with LLM assistance, separate from the solve and assist rates.

## Feedback from the course TA

> Interesting project! For good problem instances, you can also look at SMT Competition instances - https://smt-comp.github.io/2026/ from the past several years. These would also give you a way to compare to solvers in the competitions, and solving instances they couldn't solve would be a quite interesting result.

**Action: add real-world benchmarks from SMT-COMP alongside our synthetic ones.**
- Collect `QF_NIA` instances from the last several years of [SMT-COMP](https://smt-comp.github.io/2026/), drawn from SMT-LIB.
- Use the published competition results to find instances that no competing solver solved, or that are marked `unknown`. These are the headline targets: an LLM-found model for one of them can be checked by substitution, and it would be a notable result.
- Compare against the competition solvers' published results, not only against Z3.
- These instances usually have no known model, so only successes can be counted. Report them separately from the synthetic split (dataset (b) in the proposal).
- **Status:** done. See [SMT-COMP benchmarks](#smt-comp-benchmarks).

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
