import unittest
from geoshift.acquire_dvf import csv_rows

class SourceContract(unittest.TestCase):
    def test_strict_columns(self):
        self.assertEqual(list(csv_rows(b"a,b\nx,y\n",["a","b"])),[{"a":"x","b":"y"}])
        with self.assertRaisesRegex(ValueError,"allowlist"):
            list(csv_rows(b"a,b,c\nx,y,z\n",["a","b"]))
