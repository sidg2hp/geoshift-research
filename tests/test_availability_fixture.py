import unittest

from geoshift.availability_fixture import Observation, establishes_exact_availability


class HistoricalEvidence(unittest.TestCase):
    def test_every_exact_public_asset_must_predate_decision(self):
        a,b="a"*64,"b"*64
        before="2024-03-31T23:59:59Z"
        kind="public_exact_asset_capture"
        obs=lambda asset,digest,t=before,k=kind:Observation(asset,digest,t,k)
        prove=lambda observations:establishes_exact_availability({"red":a,"scl":b},observations,"2024-04-01")
        r=obs("red",a)
        self.assertTrue(prove([r,obs("scl",b)]))
        for wrong in (obs("scl",a),obs("upstream-product",b),obs("scl",b,k="upstream_publication"),
                      obs("scl",b,k="item_published"),obs("scl",b,k="asset_created"),
                      obs("scl",b,t=""),obs("scl",b,t="2024-03-31T01:00:00"),
                      obs("scl",b,t="2024-04-01T00:00:00Z")):
            with self.subTest(wrong=wrong):
                self.assertFalse(prove([r,wrong]))
        self.assertFalse(establishes_exact_availability({},[],"2024-04-01"))
