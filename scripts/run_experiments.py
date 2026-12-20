"""Run or resume the four-method CVRPTW experiment."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import json
import math
import multiprocessing
import os
from pathlib import Path
import platform
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.cvrptw.evaluation.independent_validator import validate_routes, validate_result
from src.cvrptw.io.pj import load_pj_instance
from src.cvrptw.io.solomon import load_solomon_instance
from src.cvrptw.solvers.ga_solver import GaSolver
from src.cvrptw.solvers.ortools_solver import OrtoolsSolver
from src.cvrptw.solvers.route_search_engine import SaSolver
from src.cvrptw.solvers.tsa_solver import TsaSolver


ALGORITHMS = ("SA", "TSA", "GA", "OR-Tools")
SEEDS = range(101, 111)
INPUTS = Path("data/experiment_inputs.json")
BUDGET = 60


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def dump(path, obj):
    path = Path(path)
    t = path.with_suffix(".tmp")
    t.write_bytes((json.dumps(obj, indent=2) + "\n").encode("utf-8"))
    t.replace(path)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_instance(case):
    p = Path(case["path"])
    if sha(p) != case["sha256"]:
        raise ValueError(f"Frozen input has changed: {p}")
    return load_solomon_instance(p) if case["suite"] == "solomon" else load_pj_instance(p)


def initialize(cores):
    if cores is not None:
        os.sched_setaffinity(0, {cores.get()})


def verify_route(instance, row):
    audit = validate_routes(instance, row["routes"])
    if not (row["feasible"] and audit["feasible"] and audit["vehicles"] == row["vehicles"]
            and math.isclose(audit["distance"], row["distance"], abs_tol=1e-7, rel_tol=0)
            and math.isclose(audit["duration"], row["duration"], abs_tol=1e-7, rel_tol=0)):
        raise ValueError(f"Route validation failed: {row['instance']} {row['algorithm']} {row['repeat']}")


def trial(name, case, method, repeat, budget):
    instance = load_instance(case)
    seed = 101 if method == "OR-Tools" else SEEDS[repeat-1]
    solvers = {
        "SA": lambda: SaSolver(objective_mode="lexicographic"),
        "TSA": TsaSolver, "GA": GaSolver, "OR-Tools": OrtoolsSolver,
    }
    solution = solvers[method]().solve(instance, time_limit=budget, random_seed=seed)
    check = validate_result(instance, solution)
    if not check["feasible"]:
        raise ValueError(check["errors"])
    return dict(
        instance=name, suite=case["suite"], algorithm=method, repeat=repeat, seed=seed,
        seed_policy="fixed" if method=="OR-Tools" else "random",
        budget_seconds=budget, input_sha256=case["sha256"], origin="final_runner",
        runtime_seconds=solution.runtime_seconds, iterations=solution.iterations,
        best_iteration=solution.best_iteration, routes=solution.routes,
        operators=solution.operator_statistics, **check,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selection", choices=("all", "supplement", "smoke"), default="all")
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--output-dir", type=Path, default=Path("results/reproduced"))
    args = parser.parse_args()
    cases = read(INPUTS)
    cores = sorted(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else []
    if args.workers < 1 or (args.workers > 1 and args.workers > len(cores)):
        parser.error("Use one worker on Windows, or up to the available logical CPUs on Linux")
    budget = 5 if args.selection=="smoke" else BUDGET
    todos = []
    for repeat in range(1, 11):
        for name, case in cases.items():
            for method in ALGORITHMS:
                if method=="OR-Tools" and repeat>case["ortools_repeats"]:
                    continue
                if args.selection=="supplement" and not (
                    (case["suite"]=="solomon" and method=="TSA")
                    or (name=="PJ30_wider_windows" and method in ("SA","TSA"))
                ):
                    continue
                if args.selection=="smoke" and (name!="PJ30_base" or repeat!=1):
                    continue
                todos.append((name, case, method, repeat))
    out = args.output_dir
    out.mkdir(exist_ok=True,parents=True)
    manifest = dict(selection=args.selection, budget_seconds=budget, seeds=list(SEEDS),
                    cases={name:case["sha256"] for name,case,_,_ in todos},
                    python=platform.python_version(), platform=platform.platform(), ortools=version("ortools"),
                    workers=args.workers, affinity=cores[:args.workers] if args.workers>1 else [],
                    sources={p.as_posix():sha(p) for p in [Path(__file__).resolve().relative_to(Path.cwd()), *sorted(Path("src").rglob("*.py"))]})
    m = out/"manifest.json"
    if m.exists():
        old=read(m)
        if any(old.get(k)!=v for k,v in manifest.items()):
            raise ValueError("Code or execution settings differ. Select a new output directory.")
    else:
        dump(m,{**manifest,"created_utc":datetime.now(timezone.utc).isoformat()})
    ctx=multiprocessing.get_context("spawn")
    buf=ctx.Queue() if args.workers>1 else None
    if buf is not None:
        for core in cores[:args.workers]:
            buf.put(core)
    with ProcessPoolExecutor(max_workers=args.workers, mp_context=ctx, initializer=initialize, initargs=(buf,)) as pool:
        waiting={}
        for name, case, method, repeat in todos:
            file=out/f"{name}_{method}_{repeat:02d}.json"
            if file.exists():
                row=read(file)
                if (row["instance"],row["algorithm"],row["repeat"],row["budget_seconds"],row["input_sha256"])!=(
                    name,method,repeat,budget,case["sha256"]):
                    raise ValueError(f"Unexpected record identity: {file}")
                verify_route(load_instance(case),row)
            else:
                waiting[pool.submit(trial,name,case,method,repeat,budget)]=file
        for future in as_completed(waiting):
            row=future.result()
            dump(waiting[future],row)
            print(row["instance"], row["algorithm"], row["repeat"], row["vehicles"],
                  round(row["distance"], 4), flush=True)


if __name__=="__main__":
    main()
