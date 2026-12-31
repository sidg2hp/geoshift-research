import unittest

from geoshift.modis_architecture import summary


class ArchitectureTests(unittest.TestCase):
    def test_sign_and_empty_state(self):
        scores = dict(aligned=5, shuffle=3, recipient_only=6)
        report = summary(dict(status="exploratory_2024_replay", matched_only=scores,
                              states={"a": dict(matched=3, matched_only=scores), "b": dict(matched=0)},
                              matched_gain_intervals={"shuffle": [-4, 1], "recipient_only": [0, 2]}))
        self.assertEqual((report["observed"], report["states"]), (3, 1))
        self.assertEqual(report["contrasts"]["shuffle"], dict(penalty=2, interval=[-1, 4], losses=1))
        self.assertEqual(report["contrasts"]["recipient_only"]["losses"], 0)

    def test_support_stop(self):
        with self.assertRaises(ValueError):
            summary(dict(status="insufficient_2024_support"))
