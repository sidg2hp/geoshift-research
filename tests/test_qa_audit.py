from copy import deepcopy
import unittest
from unittest.mock import patch
from urllib.error import URLError

from geoshift.qa_audit import audit_candidates


class DiagnosticAuditContract(unittest.TestCase):
    @patch("geoshift.qa_audit.time.sleep")
    def test_checkpoint_precedes_network_and_stops_on_error(self,_):
        rows=[{"sale_id":str(i),"market":"Nantes"} for i in range(3)]
        receipt={"decisions":{},"requests":0}
        checkpoints=[]
        def verify(row,city):
            self.assertEqual(checkpoints[-1]["decisions"][row["sale_id"]],"unresolved")
            if row["sale_id"]=="1":
                raise URLError("fixture")
            return True
        audit_candidates(rows,{"Nantes":{}},receipt,lambda r:checkpoints.append(deepcopy(r)),verify)
        self.assertEqual(receipt["decisions"],{"0":"accepted","1":"unresolved"})
        self.assertTrue(receipt["source_stop"])
        self.assertEqual(receipt["requests"],2)
