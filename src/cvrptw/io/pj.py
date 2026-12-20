"""Build transparent semi-synthetic PJ scenarios from a saved OSRM response."""
import argparse
import csv
import hashlib
import json
from collections import defaultdict
from math import isfinite
from pathlib import Path
from random import Random

from ..evaluation.independent_validator import validate_routes
from ..models import CvrptwInstance
from ..solvers.route_search_engine import SaSolver as RouteEvaluator


def matrix(raw, node_count, divisor):
    if len(raw) != node_count or any(len(row) != node_count for row in raw):
        raise ValueError("Matrix must match the node list")
    for i, row in enumerate(raw):
        for j, value in enumerate(row):
            if not isinstance(value, (int, float)) or not isfinite(value) or value < 0:
                raise ValueError(f"Invalid or unreachable matrix cell ({i}, {j})")
            if i == j and value != 0:
                raise ValueError(f"Nonzero matrix diagonal at node {i}")
    return [[value / divisor for value in row] for row in raw]


def write_matrix(path, ids, values):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["node_id", *ids])
        writer.writerows([node, *row] for node, row in zip(ids, values, strict=True))


def load_pj_instance(path):
    document = json.loads(path.read_text(encoding="utf-8"))
    instance = CvrptwInstance(**document["instance"])
    instance.validate()
    return instance


def cluster_first(instance, zones):
    """Keep zones separate, then append the closest feasible next stop."""
    groups = defaultdict(set)
    for node, zone in enumerate(zones[1:], start=1):
        groups[zone].add(node)
    evaluator = RouteEvaluator()
    evaluator.instance = instance
    routes = []
    for zone in sorted(groups):
        remaining = groups[zone]
        while remaining:
            route = [0, 0]
            while remaining:
                previous = route[-2]
                candidates = sorted(remaining, key=lambda node: (instance.distance_matrix[previous][node], node))
                for node in candidates:
                    candidate = [*route[:-1], node, 0]
                    if evaluator.is_feasible_route(candidate):
                        route = candidate
                        remaining.remove(node)
                        break
                else:
                    break
            if len(route) == 2:
                raise ValueError(f"No feasible single-stop route in {zone}")
            routes.append(route)
    return routes


def prepare(folder):
    nodes_path = folder / "nodes.csv"
    osrm_path = folder / "osrm_response.json"
    with nodes_path.open(encoding="utf-8", newline="") as stream:
        nodes = list(csv.DictReader(stream))
    ids = [row["node_id"] for row in nodes]
    if len(ids) != 31 or len(set(ids)) != 31 or ids[0] != "DEPOT-01":
        raise ValueError("Expected one depot followed by 30 unique stores")
    road = json.loads(osrm_path.read_text(encoding="utf-8"))
    if road["code"] != "Ok" or road.get("fallback_speed_cells"):
        raise ValueError("Valid road paths are required for all node pairs")
    distance = matrix(road["distances"], len(ids), 1000)
    travel = matrix(road["durations"], len(ids), 60)
    write_matrix(folder / "distance_m.csv", ids, road["distances"])
    write_matrix(folder / "travel_seconds.csv", ids, road["durations"])
    write_matrix(folder / "distance_km.csv", ids, distance)
    write_matrix(folder / "travel_minutes.csv", ids, travel)
    with (folder / "road_snaps.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["node_id", "road_lon", "road_lat", "snap_distance_m"])
        writer.writerows(
            [node, *snap["location"], snap["distance"]]
            for node, snap in zip(ids, road["sources"], strict=True)
        )
    rng = Random(20261215)
    demand = [0, *(rng.randint(8, 22) for _ in ids[1:])]
    service = [0, *(rng.randint(8, 15) for _ in ids[1:])]
    base_windows = [(0, 600), *([(60, 300), (180, 420), (300, 540)] * 10)]
    scenarios = [
        ("PJ30_base", demand, base_windows, 100),
        ("PJ30_high_demand", [(value * 5 + 3) // 4 for value in demand], base_windows, 100),
        ("PJ30_tighter_windows", demand, [base_windows[0], *((a + 30, b - 30) for a, b in base_windows[1:])], 100),
        ("PJ30_lower_capacity", demand, base_windows, 80),
    ]
    zones = [node["zone"] for node in nodes]
    for name, demands, windows, capacity in scenarios:
        instance = CvrptwInstance(
            name=name, distance_matrix=distance, time_matrix=travel,
            demands=demands, service_times=service, time_windows=windows,
            vehicle_count=15, vehicle_capacity=capacity,
            coordinates=[(float(node["latitude"]), float(node["longitude"])) for node in nodes],
        )
        instance.validate()
        parameters = dict(vars(instance))
        routes = cluster_first(instance, zones)
        audit = validate_routes(instance, routes)
        if not audit["feasible"]:
            raise ValueError(f"{name} baseline fails: {audit['errors']}")
        document = {
            "instance": parameters, "node_ids": ids,
            "operating_data": "simulated", "demand_unit": "cases",
            "distance_unit": "km", "time_unit": "minutes since 06:00 local time",
            "scenario_seed": 20261215,
            "nodes_sha256": hashlib.sha256(nodes_path.read_bytes()).hexdigest(),
            "osrm_sha256": hashlib.sha256(osrm_path.read_bytes()).hexdigest(),
            "baseline": {"routes": routes, **audit},
        }
        (folder / f"{name}.json").write_text(json.dumps(document, indent=2), encoding="utf-8")
        print(name, "baseline vehicles", audit["vehicles"], "distance km", round(audit["distance"], 2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, default=Path("data/pj"))
    prepare(parser.parse_args().folder)


if __name__ == "__main__":
    main()
