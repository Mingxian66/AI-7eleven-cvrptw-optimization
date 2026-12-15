"""SA: retained SA-Ref research prototype, unchanged search logic.

This is NOT the former original SaSolver baseline.
"""
from __future__ import annotations
from copy import deepcopy
import math
import random
import time
from ..models import SolverResult
from ..evaluation.independent_validator import validate_routes
from .route_search_engine import SaSolver as _RouteSearchEngine

class SaSolver:
    def __init__(self, objective_mode='lexicographic', neighbor_attempts=12, max_iterations=500000):
        self.objective_mode=objective_mode
        self.neighbor_attempts=neighbor_attempts
        self.max_iterations=max_iterations

    def solve(self, instance, time_limit=60.0, random_seed=42):
        if time_limit <= 0: raise ValueError('time_limit must be positive')
        start = time.perf_counter()
        deadline = start + time_limit
        engine = _RouteSearchEngine(objective_mode=self.objective_mode,
                          neighbor_attempts=self.neighbor_attempts)
        engine.instance = instance
        engine.random = random.Random(random_seed)
        engine.vehicle_penalty = engine._calculate_vehicle_penalty()
        engine.deadline = deadline
        initial = engine._create_initial_solution()
        rng = engine.random
        score = engine._objective_value
        ops = (engine._relocate_neighbor, engine._exchange_neighbor, engine._two_opt_neighbor)
        stats = {name: {'used':0,'accepted':0,'improved':0} for name in ('relocate','exchange','two_opt')}
        def propose(routes):
            idx = rng.randrange(len(ops))
            name = ('relocate','exchange','two_opt')[idx]
            stats[name]['used'] += 1
            candidate = ops[idx](routes)
            return candidate, name
        def accept(delta, temp):
            return delta <= 0 or rng.random() < math.exp(-min(700, delta/max(temp,1e-12)))
        def temperature(step):
            # Schedule is wall-clock based so equal time limits remain comparable.
            progress = min(1.0, (time.perf_counter()-start)/time_limit)
            return 100.0*(0.01/100.0)**progress
        current = deepcopy(initial)
        current_score = score(current)
        best = deepcopy(current)
        best_score = current_score
        best_iteration = 0
        iterations = 0
        while iterations < self.max_iterations and time.perf_counter() < deadline:
            iterations += 1
            t = temperature(iterations)
            candidate, opname = propose(current)
            if candidate is None:
                continue
            delta = score(candidate) - current_score
            if not accept(delta, t):
                continue
            current = candidate
            current_score = score(candidate)
            stats[opname]['accepted'] += 1
            if current_score < best_score-1e-9:
                best,best_score,best_iteration=deepcopy(current),current_score,iterations
                stats[opname]['improved'] += 1
        report = validate_routes(instance,best)
        if not report['feasible']:
            raise RuntimeError(f'independent validation failed: {report["errors"]}')
        return SolverResult(solver_name='sa',instance_name=instance.name,
            routes=best,total_distance=report['distance'],total_duration=report['duration'],
            vehicles_used=report['vehicles'],feasible=True,
            runtime_seconds=time.perf_counter()-start,iterations=iterations,
            best_iteration=best_iteration,random_seed=random_seed,
            objective_mode=self.objective_mode,objective_value=best_score,
            operator_statistics=stats,extra={'origin':'sa_ref','implementation':'unchanged SA-Ref branch'})
