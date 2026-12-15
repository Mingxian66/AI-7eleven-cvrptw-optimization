"""Run the 60-second PJ-30 experiment with restartable per-trial evidence."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import json
import multiprocessing
import os
from pathlib import Path
import platform
import time

from ..evaluation.independent_validator import validate_result, validate_routes
from ..io.pj import load_pj_instance
from .run_core_comparison import ALGORITHMS, make_solver

SCENARIOS = ("base", "high_demand", "lower_capacity", "tighter_windows")
SEEDS = tuple(range(101, 111))
BUDGET_SECONDS = 60


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, record):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def initialize(cpus):
    if cpus is not None:
        os.sched_setaffinity(0, {cpus.get()})


def trial(case_path, checksum, algorithm, seed):
    if digest(case_path) != checksum:
        raise ValueError(f"Scenario changed while the experiment was in progress: {case_path}")
    instance = load_pj_instance(case_path)
    started = datetime.now(timezone.utc).isoformat()
    row = {
        "scenario": instance.name, "scenario_sha256": checksum, "algorithm": algorithm,
        "seed": seed, "seed_policy": "fixed_config" if algorithm == "ortools" else "varied",
        "time_limit_seconds": BUDGET_SECONDS, "started_utc": started,
    }
    before = time.perf_counter()
    try:
        result = make_solver(algorithm).solve(instance, time_limit=BUDGET_SECONDS, random_seed=seed)
        audit = validate_result(instance, result)
        row.update(audit, routes=result.routes, solver_runtime_seconds=result.runtime_seconds,
                   iterations=result.iterations, solver_reported_feasible=result.feasible)
    except Exception as error:
        row.update(feasible=False, errors=[f"{type(error).__name__}: {error}"])
    row["wall_seconds"] = time.perf_counter() - before
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--output-dir", type=Path, default=Path("results/pj_formal_60s"))
    args = parser.parse_args()
    workers = args.workers
    if workers < 1:
        parser.error("--workers must be positive")
    cpu_ids = sorted(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else []
    if cpu_ids and workers > len(cpu_ids):
        parser.error("More workers than available logical CPUs")
    if workers > 1 and not cpu_ids:
        parser.error("Use a single worker on Windows to avoid oversubscribed timed comparisons")
    out = args.output_dir
    out.mkdir(parents=True, exist_ok=True)
    cases = [Path(f"data/pj/PJ30_{name}.json") for name in SCENARIOS]
    solvers = Path("src/cvrptw")
    manifest = {
        "cases": {path.stem: digest(path) for path in cases},
        "source": {file.as_posix(): digest(file) for file in sorted(solvers.rglob("*.py"))},
        "algorithms": list(ALGORITHMS), "budget_seconds": BUDGET_SECONDS,
        "stochastic_seeds": list(SEEDS), "ortools_fixed_invocations_per_case": 1,
        "baseline_invocations_per_case": 1,
        "python": platform.python_version(), "platform": platform.platform(),
        "machine": platform.machine(), "ortools_version": version("ortools"),
        "worker_count": workers, "distinct_cpu_affinity": bool(cpu_ids and workers > 1),
    }
    manifest_path = out / "manifest.json"
    if manifest_path.exists():
        old = json.loads(manifest_path.read_text(encoding="utf-8"))
        if any(old.get(k) != v for k, v in manifest.items()):
            raise ValueError("Experiment settings or code changed. Use a new output directory.")
    else:
        manifest["created_utc"] = datetime.now(timezone.utc).isoformat()
        save(manifest_path, manifest)

    jobs = []
    for path in cases:
        case = json.loads(path.read_text(encoding="utf-8"))
        instance = load_pj_instance(path)
        filename = out / f"{path.stem}_baseline.json"
        routes = case["baseline"]["routes"]
        audit = validate_routes(instance, routes)
        if not audit["feasible"]:
            raise ValueError(f"Infeasible baseline: {path}")
        save(filename, {"scenario": path.stem, "scenario_sha256": manifest["cases"][path.stem],
                        "algorithm": "cluster_first", "routes": routes, **audit})
        for algorithm in ALGORITHMS:
            for seed in ((SEEDS[0],) if algorithm == "ortools" else SEEDS):
                file = out / f"{path.stem}_{algorithm}_{seed}.json"
                if not file.exists():
                    jobs.append((file, path, manifest["cases"][path.stem], algorithm, seed))
    ctx = multiprocessing.get_context("spawn")
    cpus = ctx.Queue() if cpu_ids and workers > 1 else None
    if cpus is not None:
        for cpu in cpu_ids[:workers]:
            cpus.put(cpu)
    with ProcessPoolExecutor(max_workers=workers, mp_context=ctx, initializer=initialize, initargs=(cpus,)) as pool:
        pending = {pool.submit(trial, *job[1:]): job[0] for job in jobs}
        for future in as_completed(pending):
            file = pending[future]
            row = future.result()
            save(file, row)
            print(file.stem, row["feasible"], row.get("vehicles"), round(row["wall_seconds"], 2), flush=True)


if __name__ == "__main__":
    main()
