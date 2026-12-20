"""Enhanced TSA with cross-route block moves and exact small-route sequencing."""
from copy import deepcopy
from functools import lru_cache
import math
import random
from statistics import median
import time

from ..evaluation.common_objective import vehicle_penalty
from ..evaluation.independent_validator import validate_routes
from ..models import SolverResult
from .route_search_engine import SaSolver as RouteEngine

def _eliminate_route(engine, routes, rng, deadline, max_routes=3):
    """Try removing a short route by best feasible insertion into remaining routes.

    Uses route-level feasibility during construction; validates complete result at end.
    """
    if len(routes) < 2:
        return None
    indices = sorted(range(len(routes)), key=lambda i: (len(routes[i]), engine.route_distance(routes[i])))[:max_routes]
    for source in indices:
        if time.perf_counter() >= deadline:
            return None
        candidate = deepcopy([r for i, r in enumerate(routes) if i != source])
        customers = routes[source][1:-1]
        # Difficult customers first; randomness breaks ties between restarts.
        customers = sorted(customers, key=lambda c: (engine.instance.time_windows[c][1], rng.random()))
        feasible = True
        for customer in customers:
            if time.perf_counter() >= deadline:
                return None
            best = None
            best_delta = math.inf
            for i, route in enumerate(candidate):
                old = engine.route_distance(route)
                for pos in range(1, len(route)):
                    if time.perf_counter() >= deadline:
                        return None
                    new_route = route[:pos] + [customer] + route[pos:]
                    if engine.is_feasible_route(new_route):
                        delta = engine.route_distance(new_route) - old
                        if delta < best_delta:
                            best, best_delta = (i, new_route), delta
            if best is None:
                feasible = False
                break
            candidate[best[0]] = best[1]
        if feasible and engine.is_feasible_solution(candidate):
            return candidate
    return None



class SearchLimit(Exception):
    """The search deadline was reached inside a route evaluation."""


def route_order(instance, deadline, observer=None):
    """Return a cached fixed-set ordering oracle using time/cost dominance."""
    distance = instance.distance_matrix
    travel = instance.time_matrix
    windows = instance.time_windows
    service = instance.service_times
    eps = 1e-9

    @lru_cache(maxsize=60000)
    def order(nodes):
        if not nodes:
            return (0, 0), 0.0
        if len(nodes) > 10 or sum(instance.demands[i] for i in nodes) > instance.vehicle_capacity + eps:
            return None
        layer = {(0, 0): [(max(0, windows[0][0]), 0.0, (0,))]}
        for _ in nodes:
            if time.perf_counter() >= deadline:
                raise SearchLimit
            following = {}
            for (mask, previous), labels in layer.items():
                for index, node in enumerate(nodes):
                    bit = 1 << index
                    if mask & bit:
                        continue
                    opening, closing = windows[node]
                    for depart, cost, path in labels:
                        arrival = depart + travel[previous][node]
                        if arrival > closing + eps:
                            continue
                        next_depart = max(opening, arrival) + service[node]
                        next_cost = cost + distance[previous][node]
                        target = following.setdefault((mask | bit, node), [])
                        if any(t <= next_depart and d <= next_cost for t, d, _ in target):
                            continue
                        target[:] = [(t, d, r) for t, d, r in target
                                     if not (next_depart <= t and next_cost <= d)]
                        target.append((next_depart, next_cost, (*path, node)))
            if not following:
                return None
            layer = following
        options = [(cost + distance[previous][0], (*path, 0))
                   for (_, previous), labels in layer.items()
                   for depart, cost, path in labels
                   if depart + travel[previous][0] <= windows[0][1] + eps]
        if not options:
            return None
        cost, route = min(options)
        if observer is not None:
            observer(route, cost)
        return route, cost

    return order


def change_route_sets(routes, rng):
    """Propose a two-route block exchange or a cyclic three-route exchange."""
    if len(routes) >= 3 and rng.random() < 0.22:
        indices = rng.sample(range(len(routes)), 3)
        groups = [set(routes[i][0][1:-1]) for i in indices]
        blocks = [set(rng.sample(sorted(group), rng.randint(1, min(2, len(group)))))
                  for group in groups]
        changes = [(group - blocks[i]) | blocks[i - 1] for i, group in enumerate(groups)]
        return "three_route_cycle", indices, changes
    indices = rng.sample(range(len(routes)), 2)
    groups = [set(routes[i][0][1:-1]) for i in indices]
    a, b = rng.choices(((1, 0), (1, 1), (2, 1), (2, 2), (3, 2), (3, 3)),
                       weights=(12, 38, 20, 20, 7, 3))[0]
    if rng.getrandbits(1):
        a, b = b, a
    sets = [set(rng.sample(sorted(group), min(size, len(group)))) for group, size in zip(groups, (a, b))]
    changes = [(group - sets[i]) | sets[1 - i] for i, group in enumerate(groups)]
    return "two_route_block", indices, changes


class TsaSolver:
    """Anneal on customer assignments and re-sequence only affected routes."""

    def solve(self, instance, time_limit=60.0, random_seed=42, route_observer=None):
        if time_limit <= 0:
            raise ValueError("time_limit must be positive")
        start = time.perf_counter()
        deadline = start + time_limit
        instance.validate()
        rng = random.Random(random_seed)
        engine = RouteEngine(objective_mode="lexicographic", neighbor_attempts=12)
        engine.instance = instance
        engine.random = rng
        engine.deadline = deadline
        penalty = vehicle_penalty(instance)
        engine.vehicle_penalty = penalty
        initial_routes = engine._create_initial_solution()
        initial = [(tuple(route), engine.route_distance(route)) for route in initial_routes]
        bound = math.ceil(sum(instance.demands) / instance.vehicle_capacity)
        order = route_order(instance, deadline, route_observer)
        nonzero = [d for row in instance.distance_matrix for d in row if d > 0]
        scale = median(nonzero) if nonzero else 1.0
        statistics = {method: {"attempted": 0, "feasible": 0, "accepted": 0, "best": 0} for method in (
            "two_route_block", "three_route_cycle", "vehicle_elimination")}
        current = initial.copy()
        best = initial.copy()
        score = sum(cost for _, cost in initial) + penalty * len(initial)
        best_score = score
        iterations = best_iteration = accepted = considered = 0
        temperature_factor = 1.0
        best_at = start
        try:
            for i, (route, cost) in enumerate(current):
                ordered = order(tuple(sorted(route[1:-1])))
                if ordered is not None and ordered[1] < cost:
                    current[i] = ordered
            score = sum(cost for _, cost in current) + penalty * len(current)
            best, best_score = current.copy(), score
            while len(current) > 1 and time.perf_counter() < deadline:
                iterations += 1
                now = time.perf_counter()
                progress = (now - start) / time_limit
                if len(current) > bound and iterations % 30 == 0:
                    method = "vehicle_elimination"
                    statistics[method]["attempted"] += 1
                    routes = _eliminate_route(engine, [list(route) for route, _ in current], rng, deadline)
                    if routes is None:
                        continue
                    proposal = [(tuple(route), engine.route_distance(route)) for route in routes]
                else:
                    method, indices, groups = change_route_sets(current, rng)
                    statistics[method]["attempted"] += 1
                    orders = [order(tuple(sorted(group))) for group in groups]
                    if any(result is None for result in orders):
                        continue
                    proposal = current.copy()
                    for index, result in zip(indices, orders):
                        proposal[index] = result
                    proposal = [(route, cost) for route, cost in proposal if len(route) > 2]
                if proposal == current:
                    continue
                statistics[method]["feasible"] += 1
                evaluated = sum(cost for _, cost in proposal) + penalty * len(proposal)
                delta = evaluated - score
                base = scale * (0.32 * (0.025 / 0.32) ** progress)
                # Reheat only after a sustained stall, without resetting the current solution.
                reheat = 1 + min(1.5, max(0, (now - best_at) / (0.15 * time_limit) - 1))
                temperature = base * temperature_factor * reheat
                considered += 1
                if delta <= 0 or rng.random() < math.exp(-min(700, delta / temperature)):
                    current, score = proposal, evaluated
                    accepted += 1
                    statistics[method]["accepted"] += 1
                    if score < best_score - 1e-8:
                        best, best_score = current.copy(), score
                        best_iteration, best_at = iterations, now
                        statistics[method]["best"] += 1
                if considered >= 150:
                    rate = accepted / considered
                    if rate < 0.15:
                        temperature_factor = min(2.0, temperature_factor * 1.08)
                    elif rate > 0.35:
                        temperature_factor = max(0.3, temperature_factor * 0.9)
                    considered = accepted = 0
        except SearchLimit:
            pass
        routes = [list(route) for route, _ in best]
        audit = validate_routes(instance, routes)
        if not audit["feasible"]:
            raise RuntimeError(f"Independent route audit failed: {audit['errors']}")
        return SolverResult(
            solver_name="tsa", instance_name=instance.name, routes=routes,
            total_distance=audit["distance"], total_duration=audit["duration"],
            vehicles_used=audit["vehicles"], feasible=True, runtime_seconds=time.perf_counter() - start,
            iterations=iterations, best_iteration=best_iteration, random_seed=random_seed,
            objective_mode="lexicographic", objective_value=best_score, operator_statistics=statistics,
            extra={"fleet_lower_bound": bound, "initial_fleet": len(initial), "cache": order.cache_info()._asdict()},
        )
