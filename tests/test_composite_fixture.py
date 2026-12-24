import unittest

import numpy as np

from geoshift.composite_fixture import Scene, common_grid_median, select_scenes


class CompositePolicyFixture(unittest.TestCase):
    def test_fixed_windows_v1_embargo_and_tiebreak(self):
        s=lambda i,t:Scene(i,t,True)
        start=s("start","2024-01-02T00:00:00Z")
        a=s("a","2024-03-30T23:59:59Z")
        b=s("b","2024-03-30T23:59:59Z")
        c=s("c","2024-03-24T12:00:00Z")
        excluded=[s("future","2024-04-02T00:00:00Z"),s("embargo","2024-03-31T00:00:00Z"),
                  s("old","2024-01-01T23:59:59Z"),Scene("off-grid","2024-03-30T23:59:59Z",False)]
        self.assertEqual(select_scenes(excluded + [b,start,a,a,c],"2024-04-01"),[a,c,start])
        with self.assertRaises(ValueError):
            select_scenes([a,s("a","2024-03-29T00:00:00Z")],"2024-04-01")

    def test_shared_band_vectors_masks_and_no_fallback(self):
        x = np.stack([np.full((4,64,64),float(v)) for v in (1,2,9)])
        valid=np.ones((3,64,64),dtype=bool)
        clear=valid.copy()
        clear[1:,0,0]=False
        clear[1,0,1]=False
        result,mask=common_grid_median(x,valid,clear,["grid"]*3)
        self.assertTrue(np.isnan(result[:,0,0]).all())
        self.assertFalse(mask[0,0])
        self.assertTrue((result[:,0,1]==5).all())
        self.assertTrue((result[:,1,1]==2).all())
        with self.assertRaises(ValueError):
            common_grid_median(x,valid,clear,["grid","grid","shifted"])
        with self.assertRaises(ValueError):
            common_grid_median(x,valid,np.zeros_like(clear),["grid"]*3)
