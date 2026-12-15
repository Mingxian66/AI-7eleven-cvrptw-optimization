import unittest
from pathlib import Path
from src.cvrptw.io.solomon import load_solomon_instance
from src.cvrptw.solvers.sa_solver import SaSolver
from src.cvrptw.solvers.tsa_solver import TsaSolver
from src.cvrptw.evaluation.independent_validator import validate_result

class CoreFourTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.instance=load_solomon_instance(Path('data/solomon/C101.txt'))
    def test_sa(self):
        result=SaSolver().solve(self.instance,time_limit=0.2,random_seed=11)
        self.assertTrue(validate_result(self.instance,result)['feasible'])
        self.assertEqual(result.solver_name,'sa')
    def test_tsa(self):
        result=TsaSolver().solve(self.instance,time_limit=0.2,random_seed=11)
        self.assertTrue(validate_result(self.instance,result)['feasible'])
        self.assertEqual(result.solver_name,'tsa')

if __name__=='__main__':unittest.main()
