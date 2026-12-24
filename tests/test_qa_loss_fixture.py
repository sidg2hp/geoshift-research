import unittest

import numpy as np

from geoshift.imagery import qa_for, qa_pass
from geoshift.qa_loss_fixture import partition


class QALossFixtures(unittest.TestCase):
    def test_each_current_class_and_overlap_assignment(self):
        scl = np.tile(np.arange(16,dtype=np.uint8),(64,4))
        valid = np.ones((64,64),dtype=bool)
        valid[0,:] = False
        bins = partition(scl,valid)
        self.assertEqual(bins, {
            "red_invalid":64, "scl_nodata_with_valid_red":252, "cloud_with_valid_red":756,
            "shadow_with_valid_red":252, "other_rejected_scl_with_valid_red":504, "clear":2268})
        clear,qa = qa_for(scl,[valid])
        self.assertEqual(bins["clear"],int(clear.sum()))
        self.assertFalse(qa_pass(qa))
        self.assertEqual(sum(bins.values()),4096)

    def test_nearest_grid_and_nodata_match_loss_partition(self):
        from rasterio.transform import from_origin
        from rasterio.warp import reproject, Resampling
        src = np.full((32,32),4,dtype=np.uint8)
        src[0,0]=0
        src[0,1]=9
        scl = np.zeros((64,64),dtype=np.uint8)
        reproject(src,scl,src_transform=from_origin(400000,5200000,20,20),
                  dst_transform=from_origin(400000,5200000,10,10),
                  src_crs="EPSG:32630",dst_crs="EPSG:32630",
                  src_nodata=0,dst_nodata=0,resampling=Resampling.nearest)
        bins = partition(scl,np.ones(scl.shape,dtype=bool))
        self.assertEqual(bins["scl_nodata_with_valid_red"],4)
        self.assertEqual(bins["cloud_with_valid_red"],4)
        self.assertEqual(bins["clear"],4088)
