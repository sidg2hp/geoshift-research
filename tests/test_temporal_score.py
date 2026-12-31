import unittest
from datetime import datetime, timezone
from unittest.mock import patch
from geoshift import modis_temporal_score as m


class ScoreTest(unittest.TestCase):
    def setUp(self):
        self.pred = {f"2026:{code}{i:03}":dict(state=s, matched=True, aligned=101, shuffle=100,
                     recipient_only=100, anchor=100, always_fuse=100, mao=100)
                     for code,s in m.p.TARGET_STATES.items() for i in range(5)}
        self.labels = {k:dict(status="observed", **{"yield":100}) for k in self.pred}

    def test_sign_and_both_controls(self):
        self.assertEqual(m.decide(self.pred,self.labels)["decision"],"replication")
        for r in self.pred.values():
            r["shuffle"]=102
        self.assertEqual(m.decide(self.pred,self.labels)["decision"],"inconclusive")
        for r in self.pred.values():
            r["recipient_only"]=102
        self.assertEqual(m.decide(self.pred,self.labels)["decision"],"contradiction")

    def test_no_score_on_suppression(self):
        self.labels[next(iter(self.labels))]={"status":"suppressed"}
        result=m.decide(self.pred,self.labels)
        self.assertEqual(set(result),{"status","states"})
        self.labels["2025:99999"]={}
        with self.assertRaises(ValueError):
            m.decide(self.pred,self.labels)

    def test_match_gate(self):
        for i,r in enumerate(self.pred.values()):
            r["matched"]=i<29
        self.assertNotIn("decision",m.decide(self.pred,self.labels))
        list(self.pred.values())[29]["matched"]=True
        self.assertIn("decision",m.decide(self.pred,self.labels))

    def test_release_and_edition(self):
        now=datetime(2027,3,1,tzinfo=timezone.utc)
        evidence=dict(url="https://www.nass.usda.gov/example",published_utc="2027-02-25T17:00:00Z",
                      crop_year=2026,product="county corn grain yield",verified_published=True)
        when=m.release(evidence,now)
        with self.assertRaises(ValueError):
            m.release(evidence,datetime(2027,2,1,tzinfo=timezone.utc))
        with self.assertRaises(ValueError):
            m.release(dict(evidence,verified_published=False),now)
        src=dict(publication_date="2027-02-26",last_modified="Fri, 26 Feb 2027 07:13:04 GMT",
                 url="https://www.nass.usda.gov/datasets/qs.crops_20270226.txt.gz")
        index=dict(schema_version=3,product_name="NASS county crop yields",source=src,
                   refreshed_at="2027-02-27T00:00:00Z")
        self.assertEqual(m.edition(index,when,now),src)
        with self.assertRaises(ValueError):
            m.edition(index,now,now)

    def test_modified_lock_stops_before_network(self):
        with patch.object(m.p,"digest",return_value="wrong"), patch.object(m.BASE,"bounded") as fetch:
            with self.assertRaises(ValueError):
                m.evaluate("anything")
            fetch.assert_not_called()

    def test_synthetic_release_to_score(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from hashlib import sha1, sha256
        import json

        class Clock(datetime):
            @classmethod
            def now(cls,tz):
                return cls(2027,3,1,tzinfo=tz)

        encode=lambda obj: json.dumps(obj).encode()
        revision="a"*40
        keys=[k[5:] for k in self.pred]
        payloads={"scripts/refresh.py":b"synthetic",
                  "data/index.json":encode(dict(schema_version=3,product_name="NASS county crop yields",
                     refreshed_at="2027-02-27T00:00:00Z",source=dict(publication_date="2027-02-26",
                     last_modified="Fri, 26 Feb 2027 07:13:04 GMT",
                     url="https://www.nass.usda.gov/datasets/qs.crops_20270226.txt.gz")))}
        for k in keys:
            series={"class":"ALL CLASSES","prodn_practice":"ALL PRODUCTION PRACTICES",
                    "util_practice":"GRAIN","unit":"BU / ACRE","canonical":True,"statistic":"YIELD",
                    "values":{"2026":100,"2025":500},"suppressed":{},"raw":{}}
            payloads[m.BASE.county_path(k)]=encode(dict(schema_version=3,county=dict(code=k[2:]),
                state=dict(fips=k[:2],alpha=m.p.TARGET_STATES[k[:2]]),
                commodity=dict(slug="corn",desc="CORN"),series=[series]))
        entries=[dict(type="blob",path=k,size=len(v),sha=sha1(f"blob {len(v)}\0".encode()+v).hexdigest())
                 for k,v in payloads.items()]
        def fake(url,limit):
            self.assertNotIn("/commits/", url)
            if url == m.API:
                return encode(dict(default_branch="main"))
            if url == m.API + "/git/ref/heads/main":
                return encode(dict(ref="refs/heads/main", object=dict(type="commit", sha=revision)))
            if url==m.API+"/git/trees/"+revision+"?recursive=1":
                return encode(dict(truncated=False,tree=entries))
            if "/counties/" in url:
                self.assertTrue(m.PIN.exists())
            return payloads[url.removeprefix(m.RAW+"/"+revision+"/")]

        with TemporaryDirectory() as tmp, patch("geoshift.pilot.PRIVATE", Path(tmp)):
            root=Path(tmp)
            dest=root/"eval"
            (root/"notice.bin").write_bytes(b"synthetic")
            evidence=root/"release.json"
            evidence.write_bytes(encode(dict(url="https://www.nass.usda.gov/example",
                published_utc="2027-02-25T17:00:00Z",verified_published=True,crop_year=2026,
                product="county corn grain yield",notice_sha256=sha256(b"synthetic").hexdigest())))
            with patch.multiple(m,DEST=dest,PIN=dest/"pin.json",datetime=Clock,
                                PARSER=sha256(b"synthetic").hexdigest()), \
                    patch.object(m,"audit",return_value=(keys,self.pred)),patch.object(m.BASE,"bounded",fake):
                m.pin(evidence)
                with self.assertRaises(ValueError):
                    m.evaluate("wrong")
                m.evaluate(m.p.digest(m.PIN))
                self.assertEqual(m.p.read(dest/"results.json")["operational"]["decision"],"replication")
                with self.assertRaises(ValueError):
                    m.pin(evidence)

    def test_wrong_branch_fails_before_tree(self):
        replies = [b'{"default_branch":"main"}', b'{"ref":"refs/heads/other"}']
        with patch.object(m.BASE, "bounded", side_effect=replies) as fetch:
            with self.assertRaisesRegex(ValueError, "branch reference"):
                m.mirror_revision()
            self.assertEqual(fetch.call_count, 2)
