import hashlib
import json
import unittest

from geoshift.imagery import key_for
from geoshift.qa_diagnostic import accepted_subset, summarize


class QADiagnosticContract(unittest.TestCase):
    def test_dispatch_requires_complete_and_exact_audit(self):
        rows=[{"sale_id":str(i)} for i in range(2)]
        roster={"candidate_keys":rows}
        digest=hashlib.sha256(json.dumps(roster,sort_keys=True,separators=(",",":")).encode()).hexdigest()
        receipt={"schema":"geoshift.qa-audit/v1","roster_sha256":digest,"requests":2,
                 "decisions":{"0":"accepted","1":"quarantined"}}
        self.assertEqual(accepted_subset(roster,rows,receipt),rows[:1])
        for bad in (dict(receipt,decisions={"0":"accepted"}),
                    dict(receipt,decisions={"0":"accepted","1":"unresolved"}),
                    dict(receipt,roster_sha256="different")):
            with self.assertRaises(ValueError):
                accepted_subset(roster,rows,bad)

    def test_censoring_overlapping_thresholds_and_missing_diagnostic(self):
        row={"sale_id":"1","sale_day":"2024-03-01","market":"Nantes"}
        other=dict(row,sale_id="2")
        first={"status":"chip_fails_preregistered_qa",
               "qa_diagnostic":{"version":1,"stage":"full_band_intersection",
                                "below_spatial_valid":True,"below_clear":True},
               "scene_date_utc":"2024-01-01"}
        result=summarize([row,other],{"1":"accepted","2":"accepted"},{key_for(row):first})
        self.assertEqual(result["coverage"]["Nantes|1|censored_before_checkpoint"],1)
        self.assertEqual(result["outcomes"]["full_band_intersection:both"],1)
        self.assertEqual(result["scene_date_clusters"],1)
        with self.assertRaises(ValueError):
            summarize([row],{"1":"accepted"},{key_for(row):dict(first,qa_diagnostic={})})
