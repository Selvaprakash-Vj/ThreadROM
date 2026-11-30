"""M3A synthetic tests: pure numerical decisions never grant certification."""
import copy
import unittest
from threadrom.rom_core.numerical_decisions import NumericalDecisionError, review_comparisons


def evidence():
    grid=(5.,10.,15.,18.,19.,19.5)
    return {"member_shortening_mm": {
        "tolerance": 0.02,
        "comparison_points": [{
            "force_kn": f, "governing": f>=18,
            "point_verdict": "support",
            "relative_difference_band": {"lower_relative_difference": 0.001, "upper_relative_difference": 0.015},
        } for f in grid],
    }}


def evaluate(d):
    return review_comparisons(d, tolerances={"member_shortening_mm":0.02},
                              target="member_shortening_mm", forces_kn=(5.,10.,15.,18.,19.,19.5),
                              governing_forces_kn=(18.,19.,19.5))


class TestM3ADecision(unittest.TestCase):
    def test_all_support_is_review_only(self):
        r=evaluate(evidence())
        self.assertEqual(r.status,"READY_FOR_AUTHORIZED_FORMAL_REVIEW_ONLY")
        self.assertTrue(r.all_points_supported)
        self.assertFalse(hasattr(r,"certificate_issued"))

    def test_gov_reject_blocks(self):
        d=evidence(); p=d["member_shortening_mm"]["comparison_points"][3]
        p["relative_difference_band"]={"lower_relative_difference":0.021,"upper_relative_difference":0.03}
        p["point_verdict"]="reject"
        self.assertEqual(evaluate(d).status,"BLOCK_GOVERNING_REJECTION")

    def test_screening_reject_holds(self):
        d=evidence(); p=d["member_shortening_mm"]["comparison_points"][0]
        p["relative_difference_band"]={"lower_relative_difference":0.03,"upper_relative_difference":0.04}
        p["point_verdict"]="reject"
        self.assertEqual(evaluate(d).status,"HOLD_SCREENING_EXCEPTION")

    def test_governing_missing_defers(self):
        d=evidence(); p=d["member_shortening_mm"]["comparison_points"][5]
        p.pop("relative_difference_band"); p["point_verdict"]=None
        p["status"]="OUTSIDE_PAIRED_SOLVED_FORCE_DOMAIN"
        self.assertEqual(evaluate(d).status,"DEFER_GOVERNING_COMPARISON")

    def test_governing_indeterminate_defers(self):
        d=evidence(); p=d["member_shortening_mm"]["comparison_points"][4]
        p["relative_difference_band"]={"lower_relative_difference":0.019,"upper_relative_difference":0.021}
        p["point_verdict"]="indeterminate"
        self.assertEqual(evaluate(d).status,"DEFER_GOVERNING_COMPARISON")

    def test_fake_support_refused(self):
        d=evidence(); d["member_shortening_mm"]["comparison_points"][3]["relative_difference_band"]["upper_relative_difference"]=0.06
        with self.assertRaises(NumericalDecisionError):evaluate(d)

    def test_changed_tolerance_refused(self):
        d=evidence(); d["member_shortening_mm"]["tolerance"]=0.03
        with self.assertRaises(NumericalDecisionError):evaluate(d)

    def test_wrong_force_grid_refused(self):
        d=evidence(); d["member_shortening_mm"]["comparison_points"][2]["force_kn"]=16.0
        with self.assertRaises(NumericalDecisionError):evaluate(d)

    def test_missing_governing_flag_refused(self):
        d=evidence(); d["member_shortening_mm"]["comparison_points"][2]["governing"]=True
        with self.assertRaises(NumericalDecisionError):evaluate(d)

    def test_nonfinite_refused(self):
        d=evidence(); d["member_shortening_mm"]["comparison_points"][2]["relative_difference_band"]["upper_relative_difference"]=float("nan")
        with self.assertRaises(NumericalDecisionError):evaluate(d)

    def test_boolean_as_number_refused(self):
        d=evidence(); d["member_shortening_mm"]["tolerance"]=True
        with self.assertRaises(NumericalDecisionError):evaluate(d)

    def test_no_silent_missing_band(self):
        d=evidence(); d["member_shortening_mm"]["comparison_points"][2].pop("relative_difference_band")
        with self.assertRaises(NumericalDecisionError):evaluate(d)

    def test_duplicate_metric_refused(self):
        d=evidence(); d["another"] = copy.deepcopy(d["member_shortening_mm"])
        with self.assertRaises(NumericalDecisionError):evaluate(d)

    def test_target_neutral_other_response(self):
        d=evidence(); d["another_response_mpa"] = d.pop("member_shortening_mm")
        d["another_response_mpa"]["tolerance"] = 0.03
        r=review_comparisons(d,tolerances={"another_response_mpa":0.03},target="another_response_mpa",
                             forces_kn=(5.,10.,15.,18.,19.,19.5),governing_forces_kn=(18.,19.,19.5))
        self.assertTrue(r.all_points_supported)

    def test_reordering_unrelated_metric_does_not_change_decision(self):
        d=evidence(); another=copy.deepcopy(d["member_shortening_mm"])
        another["tolerance"]=0.03
        d["other_mpa"]=another
        tol={"member_shortening_mm":0.02,"other_mpa":0.03}
        a=review_comparisons(d,tolerances=tol,target="member_shortening_mm", forces_kn=(5.,10.,15.,18.,19.,19.5),governing_forces_kn=(18.,19.,19.5))
        b=review_comparisons(dict(reversed(list(d.items()))),tolerances=dict(reversed(list(tol.items()))),target="member_shortening_mm", forces_kn=(5.,10.,15.,18.,19.,19.5),governing_forces_kn=(18.,19.,19.5))
        self.assertEqual(a,b)


if __name__=="__main__":unittest.main()
