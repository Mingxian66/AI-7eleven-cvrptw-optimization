"""Verify packaged routes and build benchmark, sensitivity and route-schedule tables."""
import argparse
from collections import defaultdict
import csv
from itertools import product
import math
from pathlib import Path
from statistics import mean, stdev

from run_experiments import ALGORITHMS, BUDGET, INPUTS, load_instance, read, verify_route
from src.cvrptw.evaluation.independent_validator import validate_routes
from src.cvrptw.io.pj import cluster_first

BASELINE = "Cluster-first"
METHODS = (BASELINE, *ALGORITHMS)


def read_csv(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def write_csv(output, name, rows):
    with (output / f"{name}.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def best_run(rows):
    return min(rows, key=lambda r: (r["vehicles"], round(r["distance"], 8), r["repeat"]))


def fuel_metrics(km, rate, price, factor):
    litres = km * rate / 100
    return litres, litres * price, litres * factor


def route_schedule(instance, route, start):
    clock = start
    for index, (a,b) in enumerate(zip(route,route[1:]), 1):
        travel = instance.time_matrix[a][b]
        arrival = clock + travel
        earliest, latest = instance.time_windows[b]
        service_start = max(arrival, earliest)
        if service_start > latest+1e-7:
            raise ValueError("Archived route misses a hard time window")
        clock = service_start + instance.service_times[b]
        yield dict(stop=index, from_node=a, to_node=b, arrival_min=arrival, service_start_min=service_start,
                   service_end_min=clock, time_window_earliest_min=earliest, time_window_latest_min=latest,
                   travel_min=travel, distance_km=instance.distance_matrix[a][b], waiting_min=service_start-arrival)


def latest_departure(instance, route):
    end = instance.time_windows[0][1]
    for a,b in reversed(list(zip(route,route[1:]))):
        earliest, latest = instance.time_windows[a]
        end = min(latest, end - instance.time_matrix[a][b] - instance.service_times[a])
        if end < earliest-1e-7:
            raise ValueError("No feasible dispatch time")
    return max(end,instance.time_windows[0][0])


def validate_inventory(raw, cases, instances):
    records = defaultdict(list)
    seen = set()
    for row in raw:
        case, method, repeat = row["instance"],row["algorithm"],row["repeat"]
        key=(case,method,repeat)
        if key in seen:
            raise ValueError(f"Duplicate record: {key}")
        seen.add(key)
        meta=cases[case]
        if row["input_sha256"]!=meta["sha256"] or row["budget_seconds"]!=BUDGET or row["suite"]!=meta["suite"]:
            raise ValueError(f"Input hash, stage or budget mismatch: {key}")
        if method not in ALGORITHMS or repeat<1 or not row["feasible"]:
            raise ValueError(f"Ineligible trial: {key}")
        if method !="OR-Tools" and row["seed"]!=100+repeat:
            raise ValueError(f"Seed mismatch: {key}")
        if row.get("routes"):
            verify_route(instances[case],row)
        elif not (meta["suite"]=="solomon" and method in ("GA","OR-Tools") and row["origin"]=="verified_archive"):
            raise ValueError(f"Route evidence missing: {key}")
        records[case,method].append(row)
    for name,meta in cases.items():
        for method in ALGORITHMS:
            n=meta["ortools_repeats"] if method=="OR-Tools" else 10
            group=records[name,method]
            if {r["repeat"] for r in group}!=set(range(1,n+1)):
                raise ValueError(f"Expected {n} trials for {name}, {method}")
    return records


def baseline_for(case, instance, frozen, zones):
    routes=cluster_first(instance,zones)
    checked=validate_routes(instance,routes)
    if not checked["feasible"] or routes!=frozen["baseline"]["routes"]:
        raise ValueError(f"Cluster-first baseline failed frozen-case verification: {case}")
    return dict(instance=case,algorithm=BASELINE,repeat=1,seed=None, seed_policy="deterministic_rule",
                runtime_seconds=None,budget_seconds=None,iterations=None,origin="deterministic_rule",routes=routes,**checked)


def solver_stats(case, method, runs):
    best=best_run(runs)
    result=dict(instance=case,algorithm=method,trials=len(runs),feasible_runs=len(runs),
                best_repeat=best["repeat"],best_seed=best["seed"],best_vehicles=best["vehicles"],
                best_distance=best["distance"],best_duration=best["duration"],
                route_records=sum(bool(row.get("routes")) for row in runs))
    for metric, key in (("vehicles","vehicles"),("distance","distance"),("duration","duration"),("runtime_seconds","runtime_seconds")):
        numbers=[row[key] for row in runs if row.get(key) is not None]
        result[f"mean_{metric}"] = mean(numbers) if numbers else None
        result[f"sd_{metric}"] = stdev(numbers) if len(numbers)>1 else None
    return result


def solomon_analysis(cases, records):
    bks={r["instance"]:(int(r["vehicles"]),float(r["distance"])) for r in read_csv("data/solomon/best_known.csv")}
    rows=[]
    for case,meta in cases.items():
        if meta["suite"]!="solomon":
            continue
        for method in ALGORITHMS:
            stat=solver_stats(case,method,records[case,method])
            count,distance=bks[case]
            stat.update(bks_vehicles=count,bks_distance=distance,vehicle_gap=stat["best_vehicles"]-count,
                        distance_gap_pct_same_fleet=(100*(round(stat["best_distance"],2)-distance)/distance
                                                     if stat["best_vehicles"]==count else None))
            rows.append(stat)
    return rows


def pj_analysis(cases, instances, records, nodes):
    operational=[]
    schedules=[]
    dispatch=[]
    fuel_rows=[]
    fuel=read("evidence/fuel_parameters.json")
    start=0
    zones=[node["zone"] for node in nodes]
    for case, meta in cases.items():
        if meta["suite"]!="pj":
            continue
        ins=instances[case]
        base=baseline_for(case,ins,read(meta["path"]),zones)
        records[case,BASELINE]=[base]
        base_load=100*sum(ins.demands)/(base["vehicles"]*ins.vehicle_capacity)
        for method in METHODS:
            runs=records[case,method]
            primary=best_run(runs)
            checked=solver_stats(case,method,runs)
            v,d,t=primary["vehicles"],primary["distance"],primary["duration"]
            litre,cost,emissions=fuel_metrics(d,fuel["base_l_per_100_km"],fuel["base_myr_per_litre"],
                                              fuel["base_kg_co2_per_litre"])
            drive=wait=service=late=0.0
            visits=0
            for j,route in enumerate(primary["routes"],1):
                entries=list(route_schedule(ins,route,start))
                delay=latest_departure(ins,route)
                later=list(route_schedule(ins,route,delay))
                late+=later[-1]["service_end_min"]-delay
                for row in entries:
                    drive+=row["travel_min"]
                    wait+=row["waiting_min"]
                    service+=row["service_end_min"]-row["service_start_min"]
                    visits+=int(row["to_node"]!=0)
                    schedules.append(dict(instance=case,algorithm=method,vehicle=j,**row))
            if visits!=ins.customer_count or not math.isclose(t,drive+wait+service,abs_tol=1e-7):
                raise ValueError("Published route timing failed independent schedule check")
            utilization=100*sum(ins.demands)/(v*ins.vehicle_capacity)
            checked.update(driving_min=drive,waiting_min=wait,service_min=service,on_time_pct=100.0,
                           capacity_utilization_pct=utilization,capacity_utilization_gain_pp=utilization-base_load,
                           fuel_litres=litre,fuel_cost_myr=cost,tailpipe_co2_kg=emissions,
                           distance_reduction_pct=100*(base["distance"]-d)/base["distance"],
                           duration_reduction_pct=100*(base["duration"]-t)/base["duration"])
            operational.append(checked)
            if method==BASELINE:
                late_baseline=late
            dispatch.append(dict(instance=case,algorithm=method,early_total_min=t,late_total_min=late,
                                 early_improvement_pct=checked["duration_reduction_pct"],
                                 late_improvement_pct=100*(late_baseline-late)/late_baseline))
            for rate,price,factor in product(fuel["consumption_levels"],fuel["price_levels"],fuel["factor_levels"]):
                base_litres,base_cost,base_co2=fuel_metrics(base["distance"],rate,price,factor)
                l, c, e=fuel_metrics(d,rate,price,factor)
                fuel_rows.append(dict(instance=case,algorithm=method,distance_km=d,fuel_rate_l_per_100km=rate,
                                      price_myr_per_l=price,factor_kg_co2_per_l=factor,
                                      fuel_litres=l,fuel_cost_myr=c,tailpipe_co2_kg=e,
                                      fuel_saving_litres=base_litres-l,fuel_cost_saving_myr=base_cost-c,
                                      tailpipe_co2_saving_kg=base_co2-e))
    paired=[]
    for case,meta in cases.items():
        if meta["suite"]!="pj" or case=="PJ30_base":
            continue
        for method in ("SA","TSA","GA"):
            base={row["seed"]:row for row in records["PJ30_base",method]}
            for row in sorted(records[case,method],key=lambda r:r["seed"]):
                reference=base[row["seed"]]
                paired.append(dict(instance=case,algorithm=method,seed=row["seed"],
                                   change_vehicles=row["vehicles"]-reference["vehicles"],
                                   change_km=row["distance"]-reference["distance"],
                                   change_total_minutes=row["duration"]-reference["duration"]))
    return operational,schedules,dispatch,fuel_rows,paired


def audit_fixed_repeats(cases, instances, groups):
    rows=[]
    directory=Path("results/ortools_fixed_repeats")
    for path in sorted(directory.glob("*.json")):
        row=read(path)
        label=row["instance"]
        if row["algorithm"]!="OR-Tools" or row["input_sha256"]!=cases[label]["sha256"]:
            raise ValueError("Unexpected OR-Tools fixed configuration repeat")
        verify_route(instances[label],row)
        original=groups[label,"OR-Tools"][0]
        rows.append(dict(instance=label,algorithm="OR-Tools",repeat=row["repeat"],
                         vehicles=row["vehicles"],distance_km=row["distance"],
                         total_minutes=row["duration"],solver_seconds=row["runtime_seconds"],
                         distance_delta_km=row["distance"]-original["distance"],
                         vehicle_delta=row["vehicles"]-original["vehicles"]))
    if len(rows)!=12:
        raise ValueError("Expected the audited twelve PJ OR-Tools repeats")
    return rows


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--records",type=Path,default=Path("results/formal_records"))
    parser.add_argument("--output-dir",type=Path,default=Path("results/summary"))
    args=parser.parse_args()
    raw=[read(path) for path in sorted(args.records.glob("*.json")) if path.name!="manifest.json"]
    cases=read(INPUTS)
    instances={name:load_instance(meta) for name,meta in cases.items()}
    groups=validate_inventory(raw,cases,instances)
    solomon=solomon_analysis(cases,groups)
    pj,schedules,dispatch,fuel,paired=pj_analysis(cases,instances,groups,read_csv("data/pj/nodes.csv"))
    args.output_dir.mkdir(exist_ok=True,parents=True)
    for name,rows in (("solomon_best",solomon),("pj_summary",pj),("pj_stop_schedules",schedules),
                      ("dispatch_sensitivity",dispatch),("fuel_sensitivity",fuel),("pj_scenario_pairs",paired)):
        write_csv(args.output_dir,name,rows)
    if args.records.resolve()==Path("results/formal_records").resolve():
        write_csv(args.output_dir,"ortools_fixed_repeat_audit",audit_fixed_repeats(cases,instances,groups))
    print(f"{len(raw)} optimizer records, {sum(bool(r.get('routes')) for r in raw)} independently rechecked saved routes, 5 verified baselines.")


if __name__=="__main__":
    main()
