import math
import unittest

from geoshift.benchmark import cross_geo, metrics, support, tabular

class BenchmarkContract(unittest.TestCase):
    def test_metrics(self):
        test=[{"price_eur":10},{"price_eur":20}]
        self.assertAlmostEqual(metrics(test,[math.log(10),math.log(10)])["log_mae"],math.log(2)/2)
        with self.assertRaises(ValueError):
            metrics(test,[math.log(10)])

    def test_no_outcome_in_tabular(self):
        mock={"price_eur":99999,"t0":"2024-04-10","area_m2":88,"rooms":5,
              "longitude":2,"latitude":48,"sale_day":"2024-04-17"}
        self.assertEqual(tabular(mock),tabular(dict(mock,price_eur=12,sale_day="2040-06-12")))

    def test_near_support_rejected(self):
        a={"market":"a","parcel_id":"a","longitude":0,"latitude":47}
        b={"market":"b","parcel_id":"b","longitude":0.001,"latitude":47.001}
        with self.assertRaisesRegex(ValueError,"geometry"):
            cross_geo([a,b],"a")

    def test_support_not_n_only(self):
        a={"market":"a","longitude":0,"latitude":47}
        self.assertEqual(support([a]*99,16),{})
