import unittest
from io import StringIO
from shapely.geometry import Point
from geoshift.modis_nass_geography import history, select, p
from geoshift.modis_nass_audit import capacity


class HistoryTest(unittest.TestCase):
    def parse(self, text):
        return history(StringIO("adm_id,harvest_year,yield\n"+text), {"04":"AZ"}, {"19001"})

    def test_history_only(self):
        rows = "".join(f"US-04-001,{y},6.28\n" for y in range(2017,2020))
        rows += "".join(f"US-{s}-001,2019,forbidden\n" for s in p.RESERVED|{"01"})
        rows += "US-04-001,2025,forbidden\nUS-19-003,2019,forbidden\nUS-04-001,2020,(D)\n"
        self.assertEqual(self.parse(rows), {"04001":{str(y):100. for y in range(2017,2020)}})

    def test_no_imputation(self):
        self.assertEqual(self.parse("US-04-001,2017,6.28\nUS-04-001,2018,5\nUS-04-001,2019,(D)\n"),{})

    def test_duplicate_rejected(self):
        with self.assertRaises(ValueError):
            self.parse("US-04-001,2019,5\n"*2)

    def test_reserve_excluded(self):
        for state in p.RESERVED:
            with self.assertRaises(ValueError):
                history([], {state:"reserved"}, set())

    def test_distance_and_level_boundaries(self):
        for distance, difference, expected in [(44999,0,(1,0)),(45000,0,(2,0)),(50000,35,(2,2)),
                                               (250000,35,(2,2)),(250001,0,(2,0)),(60000,35.1,(2,0))]:
            pts = {"a":Point(0,0),"b":Point(distance,0)}
            levels = {"a":100,"b":100+difference}
            keys, n = select(pts,levels,"test")
            self.assertEqual((len(keys),n),expected)
            self.assertEqual(capacity(keys,pts,levels),n)

    def test_cycles_and_cap(self):
        points = {str(i):Point(i*60000,0) for i in range(21)}
        levels = dict.fromkeys(points, 130)
        self.assertEqual(len(select(points,levels,"test")[0]),18)
        self.assertEqual(capacity(["0","1","2"],points,levels),3)
