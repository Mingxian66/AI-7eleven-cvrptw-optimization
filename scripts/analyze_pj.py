"""Audit the formal PJ route evidence and produce tidy CSV tables."""
import argparse
from collections import defaultdict
import csv
import hashlib
from itertools import product
import json
import math
from pathlib import Path
import statistics
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.cvrptw.evaluation.independent_validator import validate_routes
from src.cvrptw.io.pj import load_pj_instance


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(folder, name, rows):
    with (folder / name).open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def reduction(base, value):
    return 100 * (base - value) / base


def fuel_metrics(km, consumption, price, factor):
    litres = km * consumption / 100
    return {"diesel_litres": litres, "fuel_cost_myr": litres * price, "tailpipe_co2_kg": litres * factor}


def assert_match(record, audit):
    if not audit["feasible"] or record["vehicles"] != audit["vehicles"]:
        raise ValueError("Route feasibility or vehicle count changed")
    for field in ("distance", "duration"):
        if not math.isclose(record[field], audit[field], abs_tol=1e-7):
            raise ValueError(f"Route {field} changed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", default=Path("results/pj_formal_60s"), type=Path)
    args = parser.parse_args()
    folder = args.results
    manifest = read(folder / "manifest.json")
    settings = read(Path("evidence/fuel_parameters.json"))
    detail = []
    summary = []
    paired = []
    sensitivity = []
    means_by_case = {}
    for scenario, digest in manifest["cases"].items():
        case_path = Path("data/pj") / f"{scenario}.json"
        if checksum(case_path) != digest:
            raise ValueError(f"Case file changed: {case_path}")
        instance = load_pj_instance(case_path)
        baseline = read(folder / f"{scenario}_baseline.json")
        if baseline["scenario_sha256"] != digest:
            raise ValueError("Baseline input hash mismatch")
        assert_match(baseline, validate_routes(instance, baseline["routes"]))
        capacity_bound = math.ceil(sum(instance.demands) / instance.vehicle_capacity)
        groups = defaultdict(list)
        for algorithm in ("cluster_first", *manifest["algorithms"]):
            seed_ids = (
                [None] if algorithm == "cluster_first" else
                manifest["stochastic_seeds"][:1] if algorithm == "ortools" else
                manifest["stochastic_seeds"]
            )
            for seed in seed_ids:
                raw = baseline if seed is None else read(folder / f"{scenario}_{algorithm}_{seed}.json")
                if (raw["scenario"], raw["algorithm"], raw.get("seed"), raw["scenario_sha256"]) != (
                    scenario, algorithm, seed, digest
                ):
                    raise ValueError(f"Run metadata mismatch: {scenario}, {algorithm}, {seed}")
                if seed is not None and raw["time_limit_seconds"] != manifest["budget_seconds"]:
                    raise ValueError("Run budget mismatch")
                row = {
                    "scenario": scenario, "algorithm": algorithm, "seed": seed,
                    "seed_policy": raw.get("seed_policy", "deterministic_rule"), "feasible": raw["feasible"],
                    "vehicle_lower_bound": capacity_bound, "total_cases": sum(instance.demands),
                    "capacity_cases": instance.vehicle_capacity, "vehicles": None,
                    "distance_km": None, "total_route_minutes": None, "pure_driving_minutes": None,
                    "waiting_minutes": None, "service_minutes": None, "utilization_pct": None,
                    "diesel_litres": None, "fuel_cost_myr": None, "tailpipe_co2_kg": None,
                    "wall_seconds": raw.get("wall_seconds"), "solver_runtime_seconds": raw.get("solver_runtime_seconds"),
                    "errors": " | ".join(raw["errors"]),
                }
                if raw["feasible"]:
                    routes = raw["routes"]
                    result = validate_routes(instance, routes)
                    assert_match(raw, result)
                    drive = sum(instance.time_matrix[a][b] for route in routes for a, b in zip(route, route[1:]))
                    service = sum(instance.service_times)
                    row.update(
                        vehicles=result["vehicles"], distance_km=result["distance"], total_route_minutes=result["duration"],
                        pure_driving_minutes=drive, waiting_minutes=max(0, result["duration"] - drive - service),
                        service_minutes=service,
                        utilization_pct=100 * sum(instance.demands) / (result["vehicles"] * instance.vehicle_capacity),
                        **fuel_metrics(result["distance"], settings["base_l_per_100_km"],
                                       settings["base_myr_per_litre"], settings["base_kg_co2_per_litre"]),
                    )
                groups[algorithm].append(row)
                detail.append(row)
        base = groups["cluster_first"][0]
        for algorithm, samples in groups.items():
            good = [r for r in samples if r["feasible"]]
            best = min(good, key=lambda x: (x["vehicles"], round(x["distance_km"], 9), x["seed"] or 0)) if good else None
            stats = dict(scenario=scenario, algorithm=algorithm, attempts=len(samples), feasible_runs=len(good),
                         feasibility_pct=100 * len(good) / len(samples), capacity_lower_bound=capacity_bound,
                         fleet_bound_hits=sum(r["vehicles"] == capacity_bound for r in good),
                         best_seed=best["seed"] if best else None)
            for key in ("vehicles", "distance_km", "total_route_minutes", "utilization_pct",
                        "diesel_litres", "fuel_cost_myr", "tailpipe_co2_kg", "wall_seconds"):
                values = [r[key] for r in good if r[key] is not None]
                stats[f"best_solution_{key}"] = best[key] if best else None
                stats[f"mean_{key}"] = statistics.mean(values) if values else None
                stats[f"sd_{key}"] = statistics.stdev(values) if len(values) > 1 else None
            for key in ("vehicles", "distance_km", "total_route_minutes", "diesel_litres", "fuel_cost_myr", "tailpipe_co2_kg"):
                stats[f"best_reduction_pct_{key}"] = reduction(base[key], best[key]) if best else None
                stats[f"mean_reduction_pct_{key}"] = reduction(base[key], stats[f"mean_{key}"]) if good else None
            stats["best_utilization_gain_pp"] = best["utilization_pct"] - base["utilization_pct"] if best else None
            stats["mean_utilization_gain_pp"] = stats["mean_utilization_pct"] - base["utilization_pct"] if good else None
            stats["best_utilization_relative_gain_pct"] = -reduction(base["utilization_pct"], best["utilization_pct"]) if best else None
            summary.append(stats)
            means_by_case[scenario, algorithm] = stats
            if best:
                for c, p, e in product(settings["consumption_levels"], settings["price_levels"], settings["factor_levels"]):
                    baseline_cost = fuel_metrics(base["distance_km"], c, p, e)
                    optimized = fuel_metrics(best["distance_km"], c, p, e)
                    sensitivity.append(dict(
                        scenario=scenario, algorithm=algorithm, l_per_100_km=c, myr_per_litre=p, kg_co2_per_litre=e,
                        **{f"baseline_{k}": v for k, v in baseline_cost.items()},
                        **{f"method_{k}": v for k, v in optimized.items()},
                        **{f"absolute_saving_{k}": baseline_cost[k] - v for k, v in optimized.items()},
                        proportional_saving_pct=reduction(base["distance_km"], best["distance_km"]),
                    ))
    by_trial = {(r["scenario"], r["algorithm"], r["seed"]): r for r in detail}
    scenario_effects = []
    for row in detail:
        if row["scenario"] == "PJ30_base":
            continue
        base = by_trial["PJ30_base", row["algorithm"], row["seed"]]
        valid = row["feasible"] and base["feasible"]
        paired.append(dict(
            scenario=row["scenario"], algorithm=row["algorithm"], seed=row["seed"],
            base_feasible=base["feasible"], scenario_feasible=row["feasible"],
            vehicles_delta=row["vehicles"] - base["vehicles"] if valid else None,
            distance_km_delta=row["distance_km"] - base["distance_km"] if valid else None,
            route_minutes_delta=row["total_route_minutes"] - base["total_route_minutes"] if valid else None,
            utilization_delta_pp=row["utilization_pct"] - base["utilization_pct"] if valid else None,
        ))
    keys = ("vehicles_delta", "distance_km_delta", "route_minutes_delta", "utilization_delta_pp")
    for (case, algorithm), stats in means_by_case.items():
        if case == "PJ30_base":
            continue
        group = [r for r in paired if (r["scenario"], r["algorithm"]) == (case, algorithm)]
        values = {key: [r[key] for r in group if r[key] is not None] for key in keys}
        scenario_effects.append(dict(
            scenario=case, algorithm=algorithm, pairs=len(group), feasible_pairs=len(values["vehicles_delta"]),
            feasibility_change_pp=stats["feasibility_pct"] - means_by_case["PJ30_base", algorithm]["feasibility_pct"],
            **{f"mean_{k}": statistics.mean(v) if v else None for k, v in values.items()},
            **{f"sd_{k}": statistics.stdev(v) if len(v) > 1 else None for k, v in values.items()},
        ))
    write(folder, "validated_trials.csv", detail)
    write(folder, "baseline_comparison.csv", summary)
    write(folder, "paired_sensitivity.csv", paired)
    write(folder, "scenario_effects.csv", scenario_effects)
    write(folder, "fuel_sensitivity.csv", sensitivity)
    print(f"Audited {len(detail)} runs including baselines. Feasible: {sum(r['feasible'] for r in detail)}")


if __name__ == "__main__":
    main()
