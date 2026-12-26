import sys
import unittest
from fractions import Fraction
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
from numeric_screen import rounded_interval, sum_check, count_percent, ratio_check, score_bounds

class NumericTests(unittest.TestCase):
    def test_precision_preserved(self):
        self.assertEqual(rounded_interval("1.20"), (Fraction(239,200),Fraction(241,200)))
        self.assertNotEqual(rounded_interval("1.20"),rounded_interval("1.2"))
    def test_rounding_compatible(self):
        self.assertEqual(sum_check(["33","33","33"],"100")["classification"],"compatible_with_rounding")
    def test_sum_difference(self):
        result=sum_check(["20.19","27.17"],"48.4")
        self.assertEqual(result["classification"],"not_explained_by_rounding_under_assumptions")
        self.assertEqual(result["minimum_gap_exact"],"49/50")
    def test_ties_conservative(self):
        self.assertEqual(count_percent(1,8,"12")["classification"],"compatible_with_rounding")
        self.assertEqual(count_percent(1,8,"13")["classification"],"compatible_with_rounding")
    def test_count(self):
        self.assertEqual(count_percent(46,292,"15.7")["classification"],"not_explained_by_rounding_under_assumptions")
        self.assertEqual(count_percent(46,292,"15.8")["classification"],"compatible_with_rounding")
    def test_ratio(self):
        self.assertEqual(ratio_check("3.7","0.020","186")["classification"],"compatible_with_rounding")
        self.assertEqual(ratio_check("-1.0","2.0","-0.5")["classification"],"compatible_with_rounding")
    def test_weighted_score_bounds(self):
        result=score_bounds([(9,4),(4,8),(2,2),(7,4)],100)
        self.assertEqual(result["calculated_maximum"],100)
        self.assertEqual(result["component_count"],22)
        self.assertEqual(result["classification"],"consistent_score_maximum")
    def test_uniform_score_needs_context(self):
        result=score_bounds([(22,4)],100)
        self.assertEqual(result["calculated_maximum"],88)
        self.assertEqual(result["classification"],"score_maximum_needs_context")
    def test_score_invalid(self):
        for args in [([],100),([(0,4)],100),([(1,-1)],100),([(True,4)],100),([(1,4)],True),([(1,4.0)],4)]:
            with self.assertRaises(ValueError):score_bounds(*args)
    def test_invalid(self):
        for x in ("1e3","NaN","0.5%",""):
            with self.assertRaises(ValueError): rounded_interval(x)
        for n,d in [(1,0),(3,2),(-1,2),(True,2)]:
            with self.assertRaises(ValueError):count_percent(n,d,"10")
        with self.assertRaises(ValueError):ratio_check("1","0.0","2")
        with self.assertRaises(ValueError):sum_check([],"1")

if __name__=="__main__":
    unittest.main()
