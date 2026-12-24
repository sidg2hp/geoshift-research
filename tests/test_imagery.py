import unittest

from geoshift.imagery import ImageReject, band_metadata, supports_native_chip


class ImageryContract(unittest.TestCase):
    def test_unapproved_raster_host(self):
        with self.assertRaisesRegex(ImageReject, "origin"):
            band_metadata({"assets":{"red":{"href":"https://outside.invalid/a.tif"}}},"red")

    def test_catalog_bbox_is_not_native_grid(self):
        from rasterio.warp import transform
        x,y=transform("EPSG:4326","EPSG:32630",[-1.55],[47.22])
        p={"longitude":-1.55,"latitude":47.22}
        item={"properties":{"proj:epsg":32630},"assets":{
            "red":{"proj:shape":[100,100],"proj:transform":[10,0,x[0]-500,0,-10,y[0]+500]}}}
        self.assertTrue(supports_native_chip(p,item,"red"))
        item["assets"]["red"]["proj:transform"][2]=x[0]-10
        self.assertFalse(supports_native_chip(p,item,"red"))

    def test_red_scl_prescreen_is_upper_bound_on_full_validity(self):
        import numpy as np
        from geoshift.imagery import qa_for,qa_pass
        scl=np.full((64,64),4,dtype=np.uint8)
        scl[:30,:]=9
        red=np.ones(scl.shape,dtype=bool)
        other=np.ones(scl.shape,dtype=bool)
        other[-4:,:]=False
        _,upper=qa_for(scl,[red])
        _,full=qa_for(scl,[red,other])
        self.assertFalse(qa_pass(upper))
        self.assertLessEqual(full["clear"],upper["clear"])
        self.assertLessEqual(full["spatial_valid"],upper["spatial_valid"])
