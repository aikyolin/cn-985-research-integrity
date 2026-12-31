import sys
import unittest
from fractions import Fraction
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
from numeric_screen import rounded_interval, sum_check, count_percent, ratio_check, score_bounds, component_percent, shared_affine_check, relative_change_check, shared_count_denominator, grouped_count_percent

class NumericTests(unittest.TestCase):
    def test_shared_denominator_vs_macro_synthetic_calibration(self):
        values = ("85.2", "87.3", "79.8", "83.6")
        sizes = (45, 55, 65, 70)
        rows = [(39,46,55,60), (39,49,56,61), (35,44,52,57), (38,47,53,58)]
        # Hypothetical fixtures only: not patient-level data or real group sizes.
        result = shared_count_denominator(values, 235)
        self.assertEqual(result["possible_shared_denominators"], [])
        for counts, percent in zip(rows, values):
            groups = list(zip(counts, sizes))
            self.assertEqual(grouped_count_percent(groups, percent, aggregation="macro")["classification"], "compatible_with_rounding")
            self.assertEqual(grouped_count_percent(groups, percent, aggregation="pooled")["classification"], "not_explained_by_rounding_under_assumptions")
    def test_shared_denominator_matches_brute_force(self):
        for values in [("0.0","100.0"), ("12","13"), ("33.3","66.7"), ("50.0","14.3")]:
            actual = shared_count_denominator(values, 50)["possible_shared_denominators"]
            expected = [n for n in range(1,51) if all(
                any(abs(Fraction(100*k,n)-Fraction(p)) <= (rounded_interval(p)[1]-Fraction(p))
                    for k in range(n+1)) for p in values)]
            self.assertEqual(actual, expected)
    def test_aggregation_requires_valid_counts(self):
        with self.assertRaises(ValueError):
            grouped_count_percent([(1,3)], "33.3", aggregation="unknown")
        for pair in [(3,2),(-1,2),(0,0),(True,2)]:
            with self.assertRaises(ValueError):
                grouped_count_percent([pair], "50.0", aggregation="macro")
        with self.assertRaises(ValueError):
            shared_count_denominator(["50.0"], True)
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
    def test_relative_change_not_percentage_points(self):
        self.assertEqual(relative_change_check("90.8","92.7","2.1")["classification"],"compatible_with_rounding")
        self.assertEqual(relative_change_check("90.8","92.7","3.0")["classification"],"not_explained_by_rounding_under_assumptions")
    def test_relative_change_negative_final(self):
        r=relative_change_check("2.0","-1.0","-150")
        self.assertEqual(r["classification"],"compatible_with_rounding")
        self.assertEqual(r["derived_interval"][0]["exact"],str(Fraction(-2000,13)))
        self.assertEqual(r["derived_interval"][1]["exact"],str(Fraction(-6000,41)))
    def test_relative_change_invalid(self):
        for x in ("0.0","-2.0"):
            with self.assertRaises(ValueError):relative_change_check(x,"1","2")
    def test_component_percent_rounding(self):
        self.assertEqual(component_percent("2.3","12.3","15.7")["classification"],"compatible_with_rounding")
        self.assertEqual(component_percent("6.4","8.2","43.9")["classification"],"compatible_with_rounding")
    def test_component_percent_bounds(self):
        r=component_percent("2.3","12.3","20.0")
        self.assertEqual(r["classification"],"not_explained_by_rounding_under_assumptions")
        self.assertEqual(r["derived_interval"][0]["exact"],str(Fraction(1125,73)))
        self.assertEqual(r["derived_interval"][1]["exact"],str(Fraction(1175,73)))
    def test_component_percent_invalid(self):
        for a,b in [("-1","2"),("0","0")]:
            with self.assertRaises(ValueError):component_percent(a,b,"20")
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
    def test_shared_affine_rounding(self):
        r=shared_affine_check("568","4.2",[("0.419","569.78"),("-0.045","567.8")])
        self.assertEqual(r["classification"],"compatible_with_rounding")
        off=Fraction(r["feasibility_witness"]["offset_exact"])
        k=Fraction(r["feasibility_witness"]["scale_exact"])
        for x,y in [("0.419","569.78"),("-0.045","567.8")]:
            xl,xh=rounded_interval(x);yl,yh=rounded_interval(y)
            self.assertLessEqual(off+k*xl,yh)
            self.assertGreaterEqual(off+k*xh,yl)
    def test_shared_affine_joint_conflict(self):
        # Each observation separately can use a different offset, but cannot
        # share one offset and scale with the other observation.
        a=("1.000","10.60");b=("1.000","11.40")
        for pair in (a,b):
            self.assertEqual(shared_affine_check("10","1.0",[pair])["classification"],"compatible_with_rounding")
        self.assertIsNone(shared_affine_check("10","1.0",[a,b])["feasibility_witness"])
    def test_shared_affine_invalid(self):
        for args in [("0","0", [("1","1")]),("1","1",[]),("1","1",[("1","2","3")])]:
            with self.assertRaises(ValueError):shared_affine_check(*args)
    def test_invalid(self):
        for x in ("1e3","NaN","0.5%",""):
            with self.assertRaises(ValueError): rounded_interval(x)
        for n,d in [(1,0),(3,2),(-1,2),(True,2)]:
            with self.assertRaises(ValueError):count_percent(n,d,"10")
        with self.assertRaises(ValueError):ratio_check("1","0.0","2")
        with self.assertRaises(ValueError):sum_check([],"1")

if __name__=="__main__":
    unittest.main()
