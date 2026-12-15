"""Summarize audited PJ routes against the deterministic cluster-first baseline."""
import argparse
import csv
import hashlib
import json
import statistics
from collections import defaultdict
from pathlib import Path

from ..evaluation.independent_validator import validate_routes
from ..io.pj import load_pj_instance
from .run_core_comparison import ALGORITHMS, write_csv


def reduction(value, baseline):
    return 100 * (baseline - value) / baseline


def audit_summary(case_path, results_folder):
    instance = load_pj_instance(case_path)
    document = json.loads(case_path.read_text(encoding="utf-8"))
    baseline = validate_routes(instance, document["baseline"]["routes"])
    if not baseline["feasible"]:
        raise ValueError("Cluster-first baseline is infeasible")
    checksum = hashlib.sha256(case_path.read_bytes()).hexdigest()
    manifest = json.loads((results_folder / "experiment_manifest.json").read_text(encoding="utf-8"))
    if manifest["instances"] != {instance.name: checksum} or not manifest["route_json_saved"]:
        raise ValueError("Case does not match the saved result manifest or routes were not saved")
    seeds = manifest["seeds"]
    totals = defaultdict(list)
    invalid = defaultdict(int)
    seen = set()
    with (results_folder / "comparison_detailed.csv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            algorithm = row["algorithm"]
            repeat = int(row["repeat"])
            key = (algorithm, repeat)
            if (
                row["instance"] != instance.name or algorithm not in ALGORITHMS
                or key in seen or not 1 <= repeat <= len(seeds)
                or int(row["seed"]) != seeds[repeat - 1]
                or float(row["time_limit_seconds"]) != manifest["time_limit_seconds"]
            ):
                raise ValueError(f"Unexpected repeat metadata: {row}")
            seen.add(key)
            if row["route_verified"] != "True" or row["feasible"] != "True":
                invalid[algorithm] += 1
                continue
            route_path = results_folder / "routes" / f"{instance.name}_{algorithm}_repeat{repeat:02d}.json"
            payload = json.loads(route_path.read_text(encoding="utf-8"))
            if (payload["instance"], payload["algorithm"], payload["seed"], payload["instance_sha256"]) != (
                instance.name, algorithm, seeds[repeat - 1], checksum
            ):
                raise ValueError(f"Route metadata mismatch: {route_path}")
            audit = validate_routes(instance, payload["routes"])
            if (
                not audit["feasible"] or audit["vehicles"] != int(row["vehicles"])
                or abs(audit["distance"] - float(row["distance"])) > 1e-6
                or abs(audit["duration"] - float(row["duration"])) > 1e-6
            ):
                raise ValueError(f"Route audit failed: {route_path}")
            totals[algorithm].append((audit, float(row["runtime_seconds"]), repeat))
    if len(seen) != len(ALGORITHMS) * len(seeds):
        raise ValueError("Incomplete set of runs")
    for algorithm in ("cluster_first", *ALGORITHMS):
        runs = [(baseline, None, None)] if algorithm == "cluster_first" else totals[algorithm]
        best, _, repeat = min(runs, key=lambda entry: (entry[0]["vehicles"], entry[0]["distance"])) if runs else ({}, None, None)
        means = {metric: statistics.mean(audit[metric] for audit, _, _ in runs) for metric in ("vehicles", "distance", "duration")} if runs else {}
        yield {
            "scenario": instance.name,
            "algorithm": algorithm,
            "verified_runs": len(runs),
            "failed_runs": invalid[algorithm],
            "best_repeat": repeat,
            "best_vehicles": best.get("vehicles"),
            "best_distance_km": best.get("distance"),
            "best_total_route_minutes": best.get("duration"),
            "best_used_capacity_pct": 100 * sum(instance.demands) / (instance.vehicle_capacity * best["vehicles"]) if best else None,
            "best_vehicle_reduction_pct": reduction(best["vehicles"], baseline["vehicles"]) if best else None,
            "best_distance_reduction_pct": reduction(best["distance"], baseline["distance"]) if best else None,
            "best_route_minutes_reduction_pct": reduction(best["duration"], baseline["duration"]) if best else None,
            "mean_vehicles": means.get("vehicles"),
            "mean_distance_km": means.get("distance"),
            "mean_total_route_minutes": means.get("duration"),
            "sd_distance_km": statistics.stdev(audit["distance"] for audit, _, _ in runs) if len(runs) > 1 else None,
            "mean_runtime_seconds": statistics.mean(runtime for _, runtime, _ in runs) if runs and algorithm != "cluster_first" else None,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", type=Path, required=True)
    parser.add_argument("--results", type=Path, required=True)
    args = parser.parse_args()
    rows = list(audit_summary(args.case, args.results))
    write_csv(args.results / "audited_baseline_comparison.csv", rows, list(rows[0]))


if __name__ == "__main__":
    main()
