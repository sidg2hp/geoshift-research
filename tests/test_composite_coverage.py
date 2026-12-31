import unittest
from urllib.error import URLError

import numpy as np

from geoshift.composite_adapter import decode_reflectance
from geoshift.composite_coverage import compare_one


class CompositeCoverageTests(unittest.TestCase):
    def test_exact_zero_and_digital_nodata_are_distinct(self):
        dn = np.array([0, 999, 1000, 1001], dtype=np.uint16)
        observed = decode_reflectance(dn, dn != 0, -1000, 10000)
        self.assertTrue(np.isnan(observed[0]))
        np.testing.assert_array_equal(observed[1:], [-0.0001, 0, 0.0001])

    def test_newest_scene_is_shared_and_qa_failure_does_not_preclude_composite(self):
        calls = []
        valid = np.ones((64, 64), dtype=bool)

        def read(item):
            calls.append(item)
            clear = valid.copy() if item != "newest" else np.zeros_like(valid)
            return (np.zeros((4, 64, 64)), valid, clear, ("grid",),
                    {"clear": float(clear.mean()), "spatial_valid": 1.0})

        entry = {"scene_reads_started": 0, "scene_reads_completed": 0}
        compare_one(entry, ["newest", "second", "third"], read, lambda: None)
        self.assertEqual(calls, ["newest", "second", "third"])
        self.assertEqual(entry["single"]["state"], "rejected")
        self.assertEqual(entry["composite"]["state"], "accepted")

    def test_incomplete_followup_preserves_observed_single_scene_arm(self):
        valid = np.ones((64, 64), dtype=bool)

        def read(item):
            if item == "second":
                raise URLError("offline")
            return (np.zeros((4, 64, 64)), valid, valid, ("grid",),
                    {"clear": 1.0, "spatial_valid": 1.0})

        entry = {"scene_reads_started": 0, "scene_reads_completed": 0}
        with self.assertRaises(URLError):
            compare_one(entry, ["newest", "second"], read, lambda: None)
        self.assertEqual(entry["single"]["state"], "accepted")
        self.assertNotIn("composite", entry)
        self.assertEqual(entry["scene_reads_completed"], 1)
