import calendar
import csv
import io
import unittest
from unittest.mock import patch

from geoshift.cropnet_pilot import RemoteH5, WX, weather_features


class CropNetTests(unittest.TestCase):
    def month(self,month,missing=None):
        output=io.StringIO()
        names=["Daily/Monthly","FIPS Code","Year","Month","State","Day","Grid Index"]
        names.extend(WX)
        names.extend(["Lat (llcrnr)","Lat (urcrnr)","Lon (llcrnr)","Lon (urcrnr)"])
        writer=csv.DictWriter(output,fieldnames=names)
        writer.writeheader()
        for day in range(1,calendar.monthrange(2020,month)[1]+1):
            if day==missing:
                continue
            row={"Daily/Monthly":"Daily","FIPS Code":"19001","Year":"2020","Month":month,
                 "State":"IOWA","Day":f"{day}.0","Grid Index":"0.0",**{p:month for p in WX},
                 "Lat (llcrnr)":41,"Lat (urcrnr)":42,"Lon (llcrnr)":-93,"Lon (urcrnr)":-92}
            writer.writerow(row)
        return output.getvalue().encode()

    def test_decimal_days_are_parsed_without_admitting_incomplete_weather(self):
        answer=weather_features([self.month(k) for k in (4,5,6)],2020,"IA",{"19001"})
        self.assertEqual(answer["19001"],[4,0]*5+[5,0]*5+[6,0]*5+[41.5,-92.5,2020])
        self.assertEqual(weather_features([self.month(4,missing=1),self.month(5),self.month(6)],
                                          2020,"IA",{"19001"}),{})

    def test_out_of_window_weather_is_refused(self):
        with self.assertRaises(ValueError):
            weather_features([self.month(k) for k in (4,5,6)],2021,"IA",{"19001"})

    def test_hdf5_ranges_require_exact_content_range_and_cache_bytes(self):
        class PartialResponse(io.BytesIO):
            status = 206
            headers = {"Content-Range": "bytes 0-7/8"}

        file = RemoteH5("test.h5",8)
        with patch("geoshift.cropnet_pilot.urlopen",return_value=PartialResponse(b"12345678")) as request:
            self.assertEqual(file.read(2),b"12")
            file.seek(5)
            self.assertEqual(file.read(3),b"678")
            self.assertEqual(file.reserved,8)
            request.assert_called_once()
        bad = PartialResponse(b"12345678")
        bad.status = 200
        with patch("geoshift.cropnet_pilot.urlopen",return_value=bad):
            with self.assertRaisesRegex(OSError,"invalid ranged"):
                RemoteH5("test.h5",8).read(2)
