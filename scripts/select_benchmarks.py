#!/usr/bin/env python
"""Pick an evaluation set: per subset, shuffle with a fixed seed and keep the first
candidates that Z3 still leaves unknown when re-checked on this machine.

A candidate must
  1. be labelled "unknown" by the stored Z3 check (z3_verdict),
  2. have a prompt (full_model/naive_v1) of at most --max-prompt-chars characters, and
  3. stay unknown in a fresh re-check (default: 10 s, seeds 0-2 x {default, qfnia}),
     run --parallel at a time so no run lands on an efficiency core.

The order is fixed before any result is seen (shuffle with --seed), so the selection
is not cherry-picked. Writes selection.json and one paste-ready prompt per pick
(system paragraph first, then the user message) to --out.

Example:
    python scripts/select_benchmarks.py --out results/2026-12-07-smtcomp-selection \\
        math-solved-cubes-disguised:4 real-ultimate:2 real-verymax:2 math-unsolved-disguised:2
"""

from __future__ import annotations

import argparse
import json
import random
import time
from pathlib import Path

from niabench.llm.prompts import prompt_for_benchmark
from niabench.solver import SolverConfig, run_z3, solver_version, verdict
from niabench.storage import read_benchmark

REPO_ROOT = Path(__file__).resolve().parent.parent
PROMPT = "full_model/naive_v1"


def prompt_text(folder: Path) -> str:
    messages, _ = prompt_for_benchmark(PROMPT, folder)
    return "\n\n".join(m["content"] for m in messages)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("picks", nargs="+", metavar="SUBSET:COUNT")
    p.add_argument("--root", type=Path, default=REPO_ROOT / "benchmarks" / "smtcomp")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--seed", type=int, default=592)
    p.add_argument("--max-prompt-chars", type=int, default=8000)
    p.add_argument("--timeout", type=float, default=10.0)
    p.add_argument("--parallel", type=int, default=2)
    args = p.parse_args()

    cfg = SolverConfig(timeout_s=args.timeout)
    (args.out / "prompts").mkdir(parents=True, exist_ok=True)
    selection = {"seed": args.seed, "prompt": PROMPT, "max_prompt_chars": args.max_prompt_chars,
                 "recheck": {"z3": solver_version("default"), "timeout_s": cfg.timeout_s, "seeds": list(cfg.seeds),
                             "strategies": list(cfg.strategies), "parallel": args.parallel},
                 "subsets": {}}
    n = 0
    for spec in args.picks:
        subset, count = spec.rsplit(":", 1)
        folders = sorted(f for f in (args.root / subset).iterdir() if (f / "meta.json").exists())
        random.Random(f"{args.seed}:{subset}").shuffle(folders)
        log = selection["subsets"][subset] = {"count": int(count), "picked": [], "rejected": []}
        for folder in folders:
            if len(log["picked"]) == int(count):
                break
            smt2, meta = read_benchmark(folder)
            rel = str(folder.relative_to(REPO_ROOT))
            if meta.get("z3_verdict") != "unknown":
                continue  # not a candidate: the stored check already solved it
            text = prompt_text(folder)
            if len(text) > args.max_prompt_chars:
                log["rejected"].append({"benchmark": rel, "why": f"prompt {len(text)} chars"})
                continue
            start = time.monotonic()
            results = run_z3(smt2, cfg, max_parallel=args.parallel)
            v = verdict(results)
            print(f"{subset}: {folder.name} -> {v} ({time.monotonic() - start:.0f} s)", flush=True)
            if v != "unknown":
                log["rejected"].append({"benchmark": rel, "why": f"re-check verdict {v}",
                                        "runs": [r.to_dict() for r in results]})
                continue
            n += 1
            name = f"{n:02d}_{subset}_{folder.name}.txt"
            (args.out / "prompts" / name).write_text(text + "\n", encoding="utf-8")
            log["picked"].append({"benchmark": rel, "prompt_file": f"prompts/{name}", "prompt_chars": len(text),
                                  "ground_truth": meta.get("ground_truth"),
                                  "runs": [r.to_dict() for r in results]})
        if len(log["picked"]) < int(count):
            print(f"warning: only {len(log['picked'])} of {count} found in {subset}")
    (args.out / "selection.json").write_text(json.dumps(selection, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"picked {n} -> {args.out}")


if __name__ == "__main__":
    main()
