import unittest
from geoshift.modis_temporal_2026 import support


class SupportTest(unittest.TestCase):
    def test_thresholds(self):
        self.assertTrue(support(dict(enumerate([3,3,3,3,3,15]))))
        self.assertFalse(support(dict(enumerate([3,3,3,3,3,14]))))
        self.assertFalse(support(dict(enumerate([2,6,6,6,6,6]))))

    def test_temporal_permutation(self):
        from geoshift.modis_temporal_2026 import checked_matches, p
        states = list(p.TARGET_STATES.items())
        donors = {}
        for code, _ in states[:6]:
            ids = [f"2026:{code}{i:03}" for i in range(5)]
            donors.update(zip(ids, ids[1:]+ids[:1]))
        gate = dict(support_gate=True, states={s:5 if i<6 else 0 for i,(_,s) in enumerate(states)},
                    donors=donors)
        self.assertEqual(checked_matches(gate, set(donors)), donors)
        key = next(iter(donors))
        with self.assertRaises(ValueError):
            checked_matches(gate, set(donors)-{key})
        other = list(donors)[5]
        donors[key], donors[other] = donors[other], donors[key]
        with self.assertRaises(ValueError):
            checked_matches(gate, set(donors))
