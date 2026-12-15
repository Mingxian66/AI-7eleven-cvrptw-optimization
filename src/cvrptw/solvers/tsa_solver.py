"""TSA: former TSA-VE-AT (vehicle elimination + adaptive temperature).

Research route-space adaptation; not canonical thermodynamic annealing.
No multi-restart. Objective: vehicle count first, then distance.
"""
from __future__ import annotations
from copy import deepcopy
import math
import random
import time
from .route_search_engine import SaSolver as _RouteSearchEngine
from ..models import SolverResult
from ..evaluation.independent_validator import validate_routes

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


class TsaSolver:
    def __init__(self, neighbor_attempts=12, max_iterations=500000):
        self.neighbor_attempts=neighbor_attempts
        self.max_iterations=max_iterations

    def solve(self, instance, time_limit=60.0, random_seed=42):
        if time_limit <= 0: raise ValueError('time_limit must be positive')
        start=time.perf_counter()
        deadline=start+time_limit
        engine=_RouteSearchEngine(objective_mode='lexicographic',neighbor_attempts=self.neighbor_attempts)
        engine.instance=instance
        engine.random=random.Random(random_seed)
        engine.vehicle_penalty=engine._calculate_vehicle_penalty()
        engine.deadline=deadline
        rng=engine.random
        enabled=('relocate','exchange','two_opt')
        ops={'relocate':engine._relocate_neighbor,'exchange':engine._exchange_neighbor,'two_opt':engine._two_opt_neighbor}
        stats={name:{'used':0,'accepted':0,'improved':0} for name in ('relocate','exchange','two_opt','vehicle_elimination')}
        current=engine._create_initial_solution()
        current_value=engine._objective_value(current)
        best,best_value=deepcopy(current),current_value
        best_iteration=0
        iterations=ve_attempts=ve_success=0
        accepted_window=tried_window=stagnant=0
        temperature_scale=1.0
        previous_delta=0.0
        while iterations < self.max_iterations and time.perf_counter() < deadline:
            now=time.perf_counter()
            iterations+=1
            progress=min(1.0,(now-start)/time_limit)
            temp=100.0*(0.01/100.0)**progress*temperature_scale
            use_ve=(iterations%30==0)
            if use_ve:
                ve_attempts+=1
                stats['vehicle_elimination']['used']+=1
                candidate=_eliminate_route(engine,current,rng,deadline)
                name='vehicle_elimination'
            else:
                name=rng.choice(enabled)
                stats[name]['used']+=1
                candidate=ops[name](current)
            if candidate is None:
                stagnant+=1
                continue
            delta=engine._objective_value(candidate)-current_value
            effective_temp=temp*(1.0+0.5*abs(previous_delta)/(1.0+abs(previous_delta)))
            previous_delta=delta
            tried_window+=1
            accepted=delta<=0 or rng.random()<math.exp(-min(700,delta/max(effective_temp,1e-12)))
            if accepted:
                current=candidate
                current_value=engine._objective_value(candidate)
                accepted_window+=1
                stats[name]['accepted']+=1
                if name=='vehicle_elimination':ve_success+=1
                if current_value<best_value-1e-9:
                    best,best_value,best_iteration=deepcopy(current),current_value,iterations
                    stats[name]['improved']+=1
                    stagnant=0
                else:stagnant+=1
            else:stagnant+=1
            if tried_window>=100:
                rate=accepted_window/tried_window
                if rate<0.15:temperature_scale=min(8.0,temperature_scale*1.35)
                elif rate>0.45:temperature_scale=max(0.25,temperature_scale*0.8)
                accepted_window=tried_window=0
            if stagnant>=1500:
                temperature_scale=min(8.0,temperature_scale*1.5)
                stagnant=0
        report=validate_routes(instance,best)
        if not report['feasible']:
            raise RuntimeError(f'Independent validation failed: {report["errors"]}')
        return SolverResult(solver_name='tsa',instance_name=instance.name,
            routes=best,total_distance=report['distance'],total_duration=report['duration'],
            vehicles_used=report['vehicles'],feasible=True,
            runtime_seconds=time.perf_counter()-start,iterations=iterations,
            best_iteration=best_iteration,random_seed=random_seed,
            objective_mode='lexicographic',objective_value=best_value,
            operator_statistics=stats,extra={'origin':'tsa_ve_at','restarts':0,
            'vehicle_elimination_attempts':ve_attempts,'vehicle_elimination_success':ve_success,
            'prototype':True,'source_code_port':False})
