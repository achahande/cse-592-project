"""Running SMT solvers on an SMT-LIB script under several seeds and strategies.

Strategies: Z3's default solver ("default"), Z3's QF_NIA tactic ("qfnia") and cvc5
("cvc5"). The defaults, used by benchmark generation, are the two Z3 strategies.

Each run happens in its own process with a hard deadline, because a solver's own
timeout is not always honored on non-linear integer problems.
"""

from __future__ import annotations

import multiprocessing as mp
import queue
import time
from dataclasses import asdict, dataclass, field

STRATEGIES = ("default", "qfnia")  # Z3; the default for generation and filtering
CVC5 = "cvc5"
ALL_STRATEGIES = STRATEGIES + (CVC5,)


@dataclass(frozen=True)
class SolverConfig:
    timeout_s: float = 10.0
    seeds: tuple[int, ...] = (0, 1, 2)
    strategies: tuple[str, ...] = STRATEGIES
    grace_s: float = 5.0  # extra wall time (process start-up, Z3 overrunning its timeout)

    def __post_init__(self) -> None:
        unknown = set(self.strategies) - set(ALL_STRATEGIES)
        if unknown:
            raise ValueError(f"unknown strategies {sorted(unknown)}; choose from {ALL_STRATEGIES}")
        if self.timeout_s <= 0 or not self.seeds:
            raise ValueError("need timeout_s > 0 and at least one seed")


@dataclass
class RunResult:
    strategy: str
    seed: int
    result: str  # "sat" | "unsat" | "unknown" | "killed" | "error"
    time_s: float | None = None
    reason: str | None = None
    model: dict[str, int | bool | str] | None = field(default=None)

    def to_dict(self) -> dict:
        return asdict(self)


def _model_value(v) -> int | bool | str:
    import z3

    if z3.is_int_value(v):
        return v.as_long()
    if z3.is_true(v) or z3.is_false(v):
        return z3.is_true(v)
    return str(v)


def solver_version(strategy: str) -> str:
    if strategy == CVC5:
        from importlib.metadata import version

        return version("cvc5")
    import z3

    return z3.get_version_string()


def _cvc5_value(term) -> int | bool | str:
    if term.isIntegerValue():
        return term.getIntegerValue()
    if term.isBooleanValue():
        return term.getBooleanValue()
    return str(term)


def _run_cvc5(smt2: str, seed: int, timeout_ms: int) -> RunResult:
    import cvc5

    tm = cvc5.TermManager()
    solver = cvc5.Solver(tm)
    solver.setOption("produce-models", "true")
    solver.setOption("tlimit-per", str(timeout_ms))
    solver.setOption("seed", str(seed))
    symbols = cvc5.SymbolManager(tm)
    parser = cvc5.InputParser(solver, symbols)
    parser.setStringInput(cvc5.InputLanguage.SMT_LIB_2_6, smt2, "formula")
    # Run the declarations and assertions; check-sat ourselves to time it alone.
    while not (cmd := parser.nextCommand()).isNull():
        if str(cmd).startswith("(check-sat"):
            break
        cmd.invoke(solver, symbols)
    start = time.perf_counter()
    result = solver.checkSat()
    elapsed = time.perf_counter() - start
    model, reason = None, None
    if result.isSat():
        model = {str(t): _cvc5_value(solver.getValue(t)) for t in symbols.getDeclaredTerms()
                 if not t.getSort().isFunction()}
        outcome = "sat"
    elif result.isUnsat():
        outcome = "unsat"
    else:
        outcome, reason = "unknown", str(result.getUnknownExplanation())
    return RunResult(CVC5, seed, outcome, elapsed, reason, model)


def _worker(index: int, smt2: str, strategy: str, seed: int, timeout_ms: int, out: mp.Queue) -> None:
    try:
        if strategy == CVC5:
            out.put((index, _run_cvc5(smt2, seed, timeout_ms)))
            return
        import z3

        for param in ("smt.random_seed", "sat.random_seed", "nlsat.seed"):
            z3.set_param(param, seed)
        z3.set_param("timeout", timeout_ms)
        solver = z3.Solver() if strategy == "default" else z3.Tactic(strategy).solver()
        solver.from_string(smt2)
        start = time.perf_counter()
        result = solver.check()
        elapsed = time.perf_counter() - start
        model, reason = None, None
        if result == z3.sat:
            m = solver.model()
            # Only the variables (arity-0 constants); models may also contain interpretations
            # of Z3's internal functions such as div0/mod0, which are not part of the answer.
            model = {str(d): _model_value(m[d]) for d in m.decls() if d.arity() == 0}
        elif result == z3.unknown:
            reason = solver.reason_unknown()
        out.put((index, RunResult(strategy, seed, str(result), elapsed, reason, model)))
    except Exception as exc:  # report, never hang the parent
        out.put((index, RunResult(strategy, seed, "error", None, repr(exc))))


def run_z3(smt2: str, cfg: SolverConfig, max_parallel: int | None = None) -> list[RunResult]:
    """Run every (strategy, seed) combination and collect the results.

    At most `max_parallel` runs execute at once (default: all of them); the rest wait their
    turn. Each run gets its own hard deadline of timeout + grace from its own start.
    """
    runs = [(strategy, seed) for strategy in cfg.strategies for seed in cfg.seeds]
    limit = len(runs) if max_parallel is None else max_parallel
    if limit < 1:
        raise ValueError("max_parallel must be at least 1")
    ctx = mp.get_context("spawn")
    out: mp.Queue = ctx.Queue()
    procs = [
        ctx.Process(target=_worker, args=(i, smt2, s, seed, int(cfg.timeout_s * 1000), out), daemon=True)
        for i, (s, seed) in enumerate(runs)
    ]

    results: dict[int, RunResult] = {}
    killed: set[int] = set()
    pending = list(range(len(runs)))
    running: dict[int, float] = {}  # index -> hard deadline
    budget = cfg.timeout_s + cfg.grace_s

    def drain(timeout: float) -> None:
        try:
            index, result = out.get(timeout=timeout)
        except queue.Empty:
            return
        results.setdefault(index, result)

    while pending or running:
        while pending and len(running) < limit:
            i = pending.pop(0)
            procs[i].start()
            running[i] = time.monotonic() + budget
        next_deadline = min(running.values())
        drain(max(0.0, min(next_deadline - time.monotonic(), 0.5)))
        now = time.monotonic()
        for i in list(running):
            p = procs[i]
            if i in results:
                p.join()
            elif not p.is_alive():
                p.join()
                drain(0.1)  # a result may still be in flight
            elif now >= running[i]:
                p.kill()
                p.join()
                killed.add(i)
            else:
                continue
            del running[i]

    while True:
        try:
            index, result = out.get(timeout=0.1)
        except queue.Empty:
            break
        results.setdefault(index, result)
    out.close()

    def missing(i: int, strategy: str, seed: int) -> RunResult:
        if i in killed:
            return RunResult(strategy, seed, "killed", reason="hard deadline exceeded")
        return RunResult(strategy, seed, "error", reason=f"worker exited with code {procs[i].exitcode} without a result")

    return [results[i] if i in results else missing(i, s, seed) for i, (s, seed) in enumerate(runs)]


def verdict(results: list[RunResult]) -> str:
    """Aggregate verdict over all runs.

    "sat" / "unsat" if any run decided; otherwise "error" if any run crashed (its outcome is
    unknown to us, so the formula must not be counted as unsolved); otherwise "unknown".
    """
    outcomes = {r.result for r in results}
    if "sat" in outcomes:
        return "sat"
    if "unsat" in outcomes:
        return "unsat"
    if "error" in outcomes:
        return "error"
    return "unknown"
