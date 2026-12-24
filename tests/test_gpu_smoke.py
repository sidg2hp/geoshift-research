import unittest
from unittest.mock import patch

from geoshift.gpu_smoke import sensor

class GPUSmokeContract(unittest.TestCase):
    @patch("geoshift.gpu_smoke.subprocess.check_output",return_value="NVIDIA GeForce RTX 3050 6GB Laptop GPU, 39.59, 5866\n")
    def test_sensor_decimal_temperature(self,_):
        self.assertEqual(sensor(),(39.59,5866))
