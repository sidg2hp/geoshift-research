import unittest

from geoshift.eda import coarse_quartiles, summarize


class EDAPrivateBoundary(unittest.TestCase):
    def test_sparse_group_only_counts(self):
        self.assertEqual(summarize([{"market":"Tiny"}],False),
                         {"Tiny":{"rows":1,"distribution":"suppressed_small_group"}})

    def test_coarse_quartiles(self):
        self.assertEqual(coarse_quartiles(range(50,85),10),[60,70,80])
        with self.assertRaises(ValueError):
            coarse_quartiles([110],10)
