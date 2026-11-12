"""Index of SMT-LIB instances with their SMT-COMP history.

Joins three public sources into one record per instance of a logic:

- the SMT-LIB benchmark list (`benchmarks-<year>.json.gz`): each instance's
  `:status` and number of assertions;
- the SMT-COMP single-query results (`results-sq-<year>.json.gz`): every
  solver's answer and time in every competition year;
- the SMT-LIB release archive (`<logic>.tar.zst` from Zenodo): file sizes.

The JSON files come from the `data/` folder of the SMT-COMP website
repository. The archive is read as a stream, so it is never unpacked.
"""

from __future__ import annotations

import csv
import gzip
import json
import tarfile
import urllib.request
from collections import defaultdict
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Callable, Iterable, Iterator, Mapping

DATA_URL = "https://raw.githubusercontent.com/SMT-COMP/smt-comp.github.io/master/data/{name}"
DECIDED = ("sat", "unsat")

# Tiers, from the competition's point of view.
NOT_RUN = "not-run"  # in the library, but not run in any of the given years
UNSOLVED_SAT = "unsolved-sat"  # never solved by any solver; SMT-LIB status sat
UNSOLVED_UNKNOWN = "unsolved-unknown"  # never solved; status unknown (may be unsat)
UNSOLVED_UNSAT = "unsolved-unsat"  # never solved; status unsat (no model to find)
SOLVED_SAT = "solved-sat"  # solved by at least one solver; status sat
SOLVED_OTHER = "solved-other"  # solved by at least one solver; status unsat or unknown
TIERS = (UNSOLVED_SAT, UNSOLVED_UNKNOWN, UNSOLVED_UNSAT, SOLVED_SAT, SOLVED_OTHER, NOT_RUN)


def results_file(year: int) -> str:
    return f"results-sq-{year}.json.gz"


def benchmarks_file(year: int) -> str:
    return f"benchmarks-{year}.json.gz"


def download(name: str, cache: Path) -> Path:
    """Fetch a file from the SMT-COMP data folder into `cache` (skipped if already there)."""
    target = cache / name
    if not target.is_file():
        cache.mkdir(parents=True, exist_ok=True)
        partial = target.with_name(target.name + ".part")
        urllib.request.urlretrieve(DATA_URL.format(name=name), partial)
        partial.replace(target)
    return target


def _read_json_gz(path: Path) -> dict:
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        return json.load(fh)


def instance_path(file: Mapping) -> str:
    """The instance's path inside its logic folder, e.g. `20220315-MathProblems/STC_0042.smt2`."""
    return "/".join([*file["family"], file["name"]])


@dataclass
class Attempt:
    year: int
    solver: str
    result: str  # lower-cased: sat, unsat, unknown, timeout, outofmemory
    wallclock_s: float | None


def load_library(benchmarks: Mapping, logic: str) -> dict[str, dict]:
    """Status and assertion count of every non-incremental instance of `logic`."""
    return {
        instance_path(b["file"]): {"status": b["status"], "asserts": b["asserts"]}
        for b in benchmarks["non_incremental"]
        if b["file"]["logic"] == logic
    }


def load_attempts(results_by_year: Mapping[int, Mapping], logic: str) -> dict[str, list[Attempt]]:
    """Every single-query attempt on an instance of `logic`, over all given years."""
    attempts: dict[str, list[Attempt]] = defaultdict(list)
    for year, results in results_by_year.items():
        for r in results["results"]:
            f = r["file"]
            if f["logic"] != logic or f["incremental"] or r["track"] != "SingleQuery":
                continue
            attempts[instance_path(f)].append(Attempt(year, r["solver"], r["result"].lower(), r["wallclock_time"]))
    return dict(attempts)


def iter_archive(archive: Path, logic: str, read: Callable[[str], bool] = lambda path: False
                 ) -> Iterator[tuple[str, int, bytes | None]]:
    """Stream an SMT-LIB release archive (`<logic>.tar.zst`) without unpacking it.

    Yields (instance path, size in bytes, content) for every instance of `logic`;
    content is read only for paths where `read(path)` is true, else None.
    """
    import zstandard  # optional dependency: pip install -e ".[smtcomp]"

    prefix = f"non-incremental/{logic}/"
    with archive.open("rb") as fh, zstandard.ZstdDecompressor().stream_reader(fh) as stream:
        with tarfile.open(fileobj=stream, mode="r|") as tar:
            for member in tar:
                if member.isfile() and member.name.startswith(prefix):
                    path = member.name[len(prefix):]
                    yield path, member.size, tar.extractfile(member).read() if read(path) else None


def archive_sizes(archive: Path, logic: str) -> dict[str, int]:
    """Size in bytes of every instance in an SMT-LIB release archive."""
    return {path: size for path, size, _ in iter_archive(archive, logic)}


@dataclass
class IndexRow:
    path: str
    family: str
    status: str
    asserts: int
    bytes: int | None
    years_run: str  # e.g. "2023;2025"
    attempts: int
    solves: int
    best_solve_s: float | None
    tier: str


def tier_of(status: str, attempts: list[Attempt]) -> str:
    if not attempts:
        return NOT_RUN
    if any(a.result in DECIDED for a in attempts):
        return SOLVED_SAT if status == "sat" else SOLVED_OTHER
    return {"sat": UNSOLVED_SAT, "unsat": UNSOLVED_UNSAT}.get(status, UNSOLVED_UNKNOWN)


def build_index(library: Mapping[str, dict], attempts: Mapping[str, list[Attempt]],
                sizes: Mapping[str, int] | None = None) -> list[IndexRow]:
    """One row per library instance. Results for instances missing from the library are ignored."""
    rows = []
    for path, info in sorted(library.items()):
        tries = attempts.get(path, [])
        solve_times = [a.wallclock_s for a in tries if a.result in DECIDED and a.wallclock_s is not None]
        rows.append(IndexRow(
            path=path,
            family=path.split("/", 1)[0],
            status=info["status"],
            asserts=info["asserts"],
            bytes=sizes.get(path) if sizes is not None else None,
            years_run=";".join(str(y) for y in sorted({a.year for a in tries})),
            attempts=len(tries),
            solves=sum(a.result in DECIDED for a in tries),
            best_solve_s=round(min(solve_times), 3) if solve_times else None,
            tier=tier_of(info["status"], tries),
        ))
    return rows


def write_index(rows: Iterable[IndexRow], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=[f.name for f in fields(IndexRow)], lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: ("" if v is None else v) for k, v in asdict(row).items()})


def read_index(path: Path) -> list[IndexRow]:
    def parse(row: dict) -> IndexRow:
        return IndexRow(
            path=row["path"],
            family=row["family"],
            status=row["status"],
            asserts=int(row["asserts"]),
            bytes=int(row["bytes"]) if row["bytes"] else None,
            years_run=row["years_run"],
            attempts=int(row["attempts"]),
            solves=int(row["solves"]),
            best_solve_s=float(row["best_solve_s"]) if row["best_solve_s"] else None,
            tier=row["tier"],
        )

    with path.open(newline="", encoding="utf-8") as fh:
        return [parse(row) for row in csv.DictReader(fh)]


def load_sources(cache: Path, years: Iterable[int], library_year: int, logic: str
                 ) -> tuple[dict[str, dict], dict[str, list[Attempt]]]:
    """Download (if needed) and load the library list and the results of the given years."""
    library = load_library(_read_json_gz(download(benchmarks_file(library_year), cache)), logic)
    results = {year: _read_json_gz(download(results_file(year), cache)) for year in years}
    return library, load_attempts(results, logic)
