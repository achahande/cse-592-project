# Milestone report

- `milestone_report.pdf`: the current draft (3 pages including references). It covers every section the milestone handout asks for, so **it can be submitted as is** if nothing below gets done.
- `milestone_report.md`: its source (Markdown, converted with pandoc).
- `milestone_report.tex`: the same report as standalone LaTeX, generated from the Markdown. Edit this one if you prefer LaTeX or Overleaf; it compiles with **XeLaTeX** (not pdfLaTeX, because the text uses Unicode such as ≤, ³ and −).

**Deadline:** the original due date was Thu Nov 12, 11:59 pm. Any submission now uses **one late day from each of us**, and the cost is the same whether we submit at 9 am or 11:59 pm on **Fri Nov 13**. Late days allow at most 2 per deliverable. If one of us has none left, the penalty is 5 points on this 10% item.

## Rebuilding the PDF

```sh
pandoc reports/milestone/milestone_report.md -o reports/milestone/milestone_report.pdf \
  --pdf-engine=xelatex -V mainfont="TeX Gyre Termes" -V monofont="DejaVu Sans Mono"
```

This needs pandoc, a TeX distribution with xelatex, and those two fonts (any serif and monospace font works). To regenerate the LaTeX file from the Markdown, use the same command with `-s -o reports/milestone/milestone_report.tex`.

**Overleaf:** upload `milestone_report.tex` and set Menu → Compiler → **XeLaTeX**. If it complains about a font, change the `\setmainfont` / `\setmonofont` lines near the top to fonts it has, or delete them.

The Markdown and the LaTeX are two copies of the same text. Pick one to edit and regenerate or drop the other, so they don't drift apart. Keep the report at 3 pages plus references.

## How the draft maps to the handout

| Handout section | Where | Status |
|---|---|---|
| Title, group | top, "Group" | done |
| Motivation; concrete problem statement with example prompts/responses | "Problem motivation and description" | done (a real prompt and the expected reply) |
| Related work: each paper's idea and our difference | "Related work" | done (GANRA, AquaForte, MCSat local search, YinYang, NeuroSAT, Solver-hard ≠ model-hard, SMT-COMP) |
| Method, technical terms defined | "Method" | done |
| Preliminary evaluation: dataset, metrics, 1–2 qualitative examples (success and failure) | "Preliminary evaluation" | dataset ✓, metrics ✓. The success example is a single LLM run; the failure example is a **pipeline** bug, not an LLM failure (see item 1). |
| Completion plan | "Completion plan" | done |

The syllabus also describes the milestone as covering "difficulties encountered", which the handout doesn't list. The draft mentions them but has no paragraph for them (item 2).

## What would make it stronger, in priority order

### 1. Small LLM pilot (most value; about half a day)

At the moment the report has exactly one LLM result. A pilot of about 40 calls with one model and the existing naive prompt (`full_model/naive_v1`) would give a solve-rate table and real success and failure examples.

| Group | Instances | Calls | Why |
|---|---|---|---|
| Famous never-solved cubes, original + disguised | `math-unsolved` and `math-unsolved-disguised`: `000028` (k=30), `000029` (k=33), `000031` (k=42), plus 2 more cube ids between `000028` and `000124` | 10 | **Recall vs. reasoning.** These answers are published (up to 17 digits). Solving the original but not the disguise means recall. |
| Cubes some competitor solved, original + disguised | `math-solved-cubes`: 5 Z3-solved (`000001`, `000002`, `000003`, `000005`, `000009`) and 5 Z3-unknown (`000004`, `000006`, `000008`, `000011`, `000012`), plus the same ids in `math-solved-cubes-disguised` | 20 | LLM vs. brute force (98/100) vs. Z3 (24/100) |
| Real-world | `real-ultimate/000001`–`000005` | 5 | small industrial formulas with `div`/`mod` |
| Synthetic | 5 Z3-`unknown` from `benchmarks/synth/*/n*/` | 5 | our own generated set |

Folder names may end in `-unknown`; use the folder that exists.

**How to run one call** (until the batch harness exists):

```sh
python scripts/ask_llm.py --prompt full_model/naive_v1 --benchmark benchmarks/smtcomp/math-unsolved/000031-unknown > reply.txt
python scripts/check_answer.py benchmarks/smtcomp/math-unsolved/000031-unknown --from-file reply.txt
```

**Cost first.** One earlier `deepseek-flash` call took 312 s and about 55k tokens. Run **5 calls**, check the usage and cost, then decide on the rest. Calls can run in parallel in separate terminals.

**Record everything** in `RESULTS.md`: model, prompt name and sha256, benchmark, reply, latency, tokens, and whether `check_answer` passed. Keep the raw replies; we skipped this last time and couldn't recover them.

**What goes into the report:**
- a small table: solve rate per group, original vs. disguised, next to Z3 and brute force;
- one real LLM success and one real LLM failure as the qualitative examples, replacing the pipeline-bug "failure";
- one sentence on recall: did any famous cube get solved, and did its disguise?

### 2. "Difficulties" paragraph (10 minutes)

Collect what's already in the draft:
- the synthetic `unknown` yield is only 3.75%;
- the runner mislabeled crashed runs as `unknown` (found and fixed);
- Z3's results depend on seed, strategy and the form of the formula;
- the one-run screen was biased (1 of 45);
- LLM calls are slow (about 5 min each).

The pilot may add more (cost, answer-format problems).

### 3. Optional, only if time remains

- **cvc5 cross-check** of `real-ultimate/000008` (`hard-ll.c_3`, unsat in all 6 Z3 runs, unsolved by every competitor). That would firm up the side finding in the report.
- **Small table fix:** "0 (1 unsat)" wraps awkwardly in Table 1.
- **Cleaner `formula.txt` for VeryMax:** it currently has noise such as `1*x5` and `+ (-x6)` copied from the SMT-LIB file. It only matters before running LLMs on `real-verymax`, which the pilot doesn't do.

## Team checklist before submitting

- [ ] Everyone has at least one late day left (or agrees to the 5-point penalty).
- [ ] Everyone has read the final draft. The syllabus requires each of us to be able to explain and defend the methods, code and results.
- [ ] Agree on the scope change in "Completion plan": SMT-COMP becomes the main evaluation, and RQ3 fine-tuning becomes a stretch goal.
- [ ] Submit on Gradescope with **all three members** added, by Fri Nov 13, 11:59 pm.
- [ ] For the final report: AI tools were used heavily (code for the SMT-COMP set, documentation, this draft), and the syllabus requires disclosing it.
