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

    def test_export_requires_original_rows_values_and_manifest_status(self):
        from unittest.mock import patch
        from geoshift.benchmark import verify_image_export
        from geoshift.imagery import key_for
        base = [{"sale_id": "mock", "price_eur": 10, "longitude": 0}]
        row = dict(base[0], image_status="chip_fails_preregistered_qa")
        manifest = {"attempts": {key_for(base[0]): {"status": row["image_status"]}}}
        with patch("geoshift.benchmark.verify_image_manifest") as provenance:
            verify_image_export([row], base, manifest)
            provenance.assert_called_once()
            for bad in ([], [row, row], [dict(row, price_eur=11)],
                        [dict(row, longitude=1)], [dict(row, image_status="not_in_bounded_image_sample")],
                        [dict(row, image_features={})]):
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    verify_image_export(bad, base, manifest)
            with self.assertRaises(ValueError):
                verify_image_export([row], base, {"attempts": {}})

    def test_invalid_qa_fails_closed(self):
        from geoshift.benchmark import valid_qa
        self.assertTrue(valid_qa({"clear": .8, "spatial_valid": .9}, .8, .9))
        for bad in (None, {}, {"clear": .7, "spatial_valid": 1},
                    {"clear": float("nan"), "spatial_valid": 1},
                    {"clear": 1, "spatial_valid": float("inf")},
                    {"clear": True, "spatial_valid": 1},
                    {"clear": ".9", "spatial_valid": 1}):
            with self.subTest(bad=bad):
                self.assertFalse(valid_qa(bad, .8, .9))
