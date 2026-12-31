import unittest

from geoshift.modis_fresh_router import fit_stability, stability_route


def observation(state, outcome=50, support=.9):
    return {"state": state, "yield": outcome, "quality": [support], "image": [0.4] * 15,
            "base": [0.0] * 34}


class SourceStabilityTests(unittest.TestCase):
    def test_default_to_fusion_outside_local_support(self):
        groups = [(observation(state), 50, 60) for state in ("IA", "MN", "MO") for _ in range(8)]
        self.assertEqual(stability_route(fit_stability(groups), (observation("TEST"), 50, 60)), (False, 3, None))

    def test_lowest_leave_one_state_out_average_controls_route(self):
        states = ("IA", "MN", "MO", "OH")
        agree = [(observation(state), 50, 60) for state in states for _ in range(8)]
        query = observation("TEST"), 50, 60
        self.assertEqual(stability_route(fit_stability(agree), query), (True, 4, 10))
        disagree = [(observation(state, 60 if state == "OH" else 50), 50, 60)
                    for state in states for _ in range(8)]
        vote, count, margin = stability_route(fit_stability(disagree), query)
        # Dropping the largest harm leaves two +10 groups and one -10, so
        # the original four-group margin still passes. A second negative
        # group makes every permissible worst-case aggregation decisive.
        self.assertTrue(vote)
        self.assertEqual(count, 4)
        self.assertAlmostEqual(margin, 10 / 3)
        two = [(observation(state, 60 if state in ("OH", "MO") else 50), 50, 60)
               for state in states for _ in range(8)]
        self.assertFalse(stability_route(fit_stability(two), query)[0])


if __name__ == "__main__":
    unittest.main()
