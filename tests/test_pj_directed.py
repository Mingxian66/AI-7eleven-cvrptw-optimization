from pathlib import Path
import unittest

from src.cvrptw.evaluation.independent_validator import validate_routes
from src.cvrptw.io.pj import load_pj_instance
from src.cvrptw.models import CvrptwInstance
from src.cvrptw.solvers.route_search_engine import SaSolver


class DirectedInputTests(unittest.TestCase):
    def test_reverse_changes_distance_and_feasibility(self):
        instance = CvrptwInstance(
            name="directed-test",
            distance_matrix=[[0, 2, 3], [7, 0, 5], [11, 13, 0]],
            time_matrix=[[0, 4, 5], [3, 0, 6], [7, 19, 0]],
            demands=[0, 1, 1],
            time_windows=[(0, 40), (0, 17), (0, 35)],
            service_times=[0, 3, 2],
            vehicle_count=1,
            vehicle_capacity=2,
        )
        engine = SaSolver()
        engine.instance = instance
        forward, reverse = [0, 1, 2, 0], [0, 2, 1, 0]
        self.assertEqual(engine.route_distance(forward), 18)
        self.assertEqual(engine.route_distance(reverse), 23)
        self.assertTrue(engine.is_feasible_route(forward))
        self.assertFalse(engine.is_feasible_route(reverse))
        audit = validate_routes(instance, [forward])
        self.assertTrue(audit["feasible"])
        self.assertEqual(audit["duration"], 22)
        self.assertFalse(validate_routes(instance, [reverse])["feasible"])

    def test_all_customers_have_a_feasible_single_stop(self):
        files = list(Path("data/pj").glob("PJ30_*.json"))
        self.assertEqual(len(files), 4)
        for path in files:
            instance = load_pj_instance(path)
            evaluator = SaSolver()
            evaluator.instance = instance
            with self.subTest(case=path.stem):
                self.assertEqual(instance.customer_count, 30)
                for node in range(1, 31):
                    self.assertTrue(evaluator.is_feasible_route([0, node, 0]), node)


if __name__ == "__main__":
    unittest.main()
