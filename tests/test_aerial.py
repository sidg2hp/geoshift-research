from datetime import date
from importlib.util import find_spec
import unittest

import numpy as np
from rasterio.io import MemoryFile
from rasterio.transform import from_origin

from geoshift.aerial import PIXELS, flight_dates, read_raster, rect_fully_dated
from geoshift.aerial_pilot import CHIP, cells_for, chip_at, image_features


def feature(key, observed="2022-07-05Z", points=None):
    return {"id": key, "geometry": None if points is None else {
                "type": "Polygon", "coordinates": [points]},
            "properties": {"date_vol": observed, "pva": 2022}}


class AerialTests(unittest.TestCase):
    def test_graph_requires_exact_counts_and_consistent_year(self):
        graph = {"type": "FeatureCollection", "features": [feature("a")],
                 "numberMatched": 1, "numberReturned": 1}
        self.assertEqual(flight_dates(graph), [date(2022, 7, 5)])
        with self.assertRaises(ValueError):
            flight_dates(dict(graph, numberMatched=2))
        with self.assertRaises(ValueError):
            flight_dates(dict(graph, features=[feature("a", "2024-01-01Z")]))

    def test_white_black_and_partial_alpha_are_invalid(self):
        values = np.array([[[255,0],[54,53]], [[255,0],[61,62]],
                           [[255,0],[77,78]], [[255,255],[128,255]]],dtype=np.uint8)
        with MemoryFile() as file:
            with file.open(driver="PNG",width=2,height=2,count=4,dtype="uint8",
                           transform=from_origin(10,20,4,4)) as dst:
                dst.write(values)
            _, valid = read_raster(file.read(),size=2)
        np.testing.assert_array_equal(valid,[[False,False],[False,True]])

    def test_chip_order_across_cells_and_date_gate(self):
        x = y = PIXELS - CHIP // 2
        data = {}
        for item in cells_for(x,y):
            cx,cy = item
            pixel = np.full((3,PIXELS,PIXELS),10*cy+cx,dtype=np.uint8)
            valid = np.ones((PIXELS,PIXELS),dtype=bool)
            data[item] = (pixel,valid,date(2022,1,1))
        arr,status = chip_at(x,y,date(2024,1,1),data)
        self.assertEqual(status,"eligible")
        self.assertEqual([arr[0,0,0],arr[0,0,-1],arr[0,-1,0],arr[0,-1,-1]],[10,11,0,1])
        self.assertEqual(len(image_features(arr)),16)
        self.assertEqual(chip_at(x,y,date(2022,1,1),data)[1],"not_presale")

    @unittest.skipUnless(find_spec("shapely"), "aerial extra required")
    def test_polygon_support_requires_union_coverage_and_no_late_overlap(self):
        early = date(2022,7,5)
        late = date(2024,1,1)
        left = feature("a",points=[(0,0),(1,0),(1,1),(0,1),(0,0)])
        right = feature("b",points=[(1,0),(2,0),(2,1),(1,1),(1,0)])
        bounds = (0,0,2,1)
        self.assertTrue(rect_fully_dated([(left,early),(right,early)],bounds,late))
        self.assertFalse(rect_fully_dated([(left,early),(right,late)],bounds,late))
        self.assertFalse(rect_fully_dated([(left,early)],bounds,late))
