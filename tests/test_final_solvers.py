"""Check that the four public methods work with the same directed input."""
from pathlib import Path
import unittest

from src.cvrptw.evaluation.independent_validator import validate_result
from src.cvrptw.io.pj import load_pj_instance
from src.cvrptw.solvers.ga_solver import GaSolver
from src.cvrptw.solvers.ortools_solver import OrtoolsSolver
from src.cvrptw.solvers.route_search_engine import SaSolver
from src.cvrptw.solvers.tsa_solver import TsaSolver


class FinalSolverTests(unittest.TestCase):
    def test_solving_uses_the_shared_validator(self):
        instance=load_pj_instance(Path("data/pj/PJ30_base.json"))
        solvers={"SA": SaSolver(objective_mode="lexicographic"), "TSA":TsaSolver(),
                 "GA":GaSolver(), "OR-Tools":OrtoolsSolver()}
        for label,solver in solvers.items():
            with self.subTest(algorithm=label):
                result=solver.solve(instance,time_limit=0.5,random_seed=101)
                self.assertTrue(validate_result(instance,result)["feasible"])


if __name__=="__main__":
    unittest.main()
