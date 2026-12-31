import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile
from geoshift.modis_independent_qualification import review, schema, header


class QualificationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def test_changed_file_rejected_before_npz_access(self):
        (self.folder / "README_USCrop.md").write_text("unreviewed")
        with self.assertRaisesRegex(ValueError, "unreviewed file"):
            review(self.folder)

    def test_dictionary_gap(self):
        path = self.folder / "fields.csv"
        path.write_text('range,var_name,length\n"(1, 1)",fips,1\n')
        with self.assertRaisesRegex(ValueError, "non-contiguous"):
            schema(path)

    def test_extra_member_stops_before_data(self):
        path = self.folder / "test.npz"
        with ZipFile(path, "w") as z:
            z.writestr("data.npy", b"")
            z.writestr("other.npy", b"")
        with self.assertRaisesRegex(ValueError, "inventory"):
            header(path)
