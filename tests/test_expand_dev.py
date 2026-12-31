import gzip
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from geoshift import expand_dev as mod
from geoshift.acquire_dvf import RESOURCE, SOURCE, SOURCE_SCHEMA


class ExpansionContract(unittest.TestCase):
    def test_receipt_versions_and_fail_closed(self):
        entry = {"sha256":"a"*64,"downloaded_bytes":3}
        manifest = {"schema":SOURCE_SCHEMA,"status":"development_engineering_only",
                    "resource_id":RESOURCE,"source":SOURCE,"source_year":2024,
                    "sources":{"Test":entry}}
        self.assertEqual(mod.source_receipts(manifest,["Test"]),(False,{"Test":("a"*64,3)}))
        legacy = dict(manifest)
        del legacy["schema"]
        self.assertEqual(mod.source_receipts(legacy,["Test"]),(False,{"Test":("a"*64,3)}))
        for bad in (dict(manifest,schema="new"), dict(manifest,source_year=2023),
                    dict(manifest,sources={"Test":dict(entry,downloaded_bytes=True)})):
            with self.assertRaises(ValueError):
                mod.source_receipts(bad,["Test"])

    def test_clean_then_interrupted_and_resumed(self):
        from copy import deepcopy
        from urllib.error import URLError
        with TemporaryDirectory() as root:
            private=Path(root)
            expanded=private/"expanded-v1"
            (private/"raw").mkdir()
            expanded.mkdir()
            cities={m:{"commune":m} for m in ("Nantes","Toulouse","Bordeaux")}
            rows={m:[{"sale_id":f"{m}:{i}","market":m} for i in range(32)] for m in cities}
            source={"schema":SOURCE_SCHEMA,"status":"development_engineering_only",
                    "resource_id":RESOURCE,"source":SOURCE,"source_year":2024,
                    "sources":{},"markets":{}}
            prior=[]
            for m in cities:
                blob=m.encode()
                (private/"raw"/f"dvf-2024-development-{m}.csv.gz").write_bytes(gzip.compress(blob))
                source["sources"][m]={"sha256":hashlib.sha256(blob).hexdigest(),"downloaded_bytes":len(blob)}
                source["markets"][m]={"mutation_audit":{"retained":24}}
                prior.extend(rows[m][:24])
            store={"source-manifest.json":source,"sales.json":prior}
            def write(path,value):
                store[str(path.relative_to(private))]=deepcopy(value)
                path.touch()
            def read(path):
                return deepcopy(store[path])
            with patch.multiple(mod,PRIVATE=private,EXPANDED=expanded,read_private_json=read,write_private_json=write,
                                read_config=lambda:{"markets":cities,"lead_days":7},validate_rows=lambda *_:None,
                                extract_sales=lambda _,m,*args:(rows[m],{})):
                with patch.object(mod,"audit_mutation",side_effect=URLError("mock interruption")):
                    mod.run(1)
                progress=store["expanded-v1/audit-progress.json"]
                self.assertEqual(progress["schema"],mod.AUDIT_SCHEMA)
                self.assertEqual(progress["status"],"incomplete")
                self.assertEqual(progress["network_requests"],1)
                self.assertEqual(progress["unresolved_requests"],1)
                self.assertEqual(len(progress["adjudicated"]),72)
                with patch.object(mod,"audit_mutation",return_value=True) as audit:
                    mod.run(24)
                    self.assertEqual(audit.call_count,24)
                progress=store["expanded-v1/audit-progress.json"]
                self.assertEqual(progress["network_requests"],25)
                self.assertEqual(progress["status"],"audit_complete_not_scored")
                self.assertEqual(len(store["expanded-v1/sales.json"]),96)
                with patch.object(mod,"audit_mutation") as audit:
                    mod.run(1)
                    audit.assert_not_called()
                del progress["adjudicated"][next(iter(progress["adjudicated"]))]
                with self.assertRaises(ValueError):
                    mod.run(1)
