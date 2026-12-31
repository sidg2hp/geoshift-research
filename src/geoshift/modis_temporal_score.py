"""Outcome access is explicit, gated and restricted to the frozen 2026 roster."""
import argparse
import json
import re
from datetime import datetime, timezone, date
from email.utils import parsedate_to_datetime
from hashlib import sha1, sha256
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

from .modis_temporal_2026 import OUT, p, score, checked_matches

BASE = score.BASE
LOCK = "aa5e50a2d215474e3a1ff96fe5c55b1e6b517226f1520e11fc7f997b1db22b3f"
PARSER = "c8722166e9f6996743550dcd6db7db1edd74dc13bb9e721dceaa8e8f4c12830d"
DEST = OUT / "evaluation-v1"
PIN = DEST / "pre-outcome-lock.json"
API = "https://api.github.com/repos/" + BASE.REPO
RAW = "https://raw.githubusercontent.com/" + BASE.REPO


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def audit():
    path = OUT / "forecast-lock.json"
    require(p.digest(path) == LOCK, "forecast digest")
    lock = p.read(path)
    for record in (lock, p.read(OUT/"registration.json"), p.read(OUT/"archive-lock.json"),
                   p.read(score.SCORE/"forecast-lock.json")):
        require(all(p.digest(p.ROOT/k)==v for k,v in record["files"].items()), "input changed")
    keys = p.read(OUT/"registration.json")["target"]
    preds = lock["predictions"]["operational"]
    require(len(keys)==len(preds)==120 and set(preds)=={"2026:"+k for k in keys}
            and all(re.fullmatch(r"[0-9]{5}",k) and k[:2] in p.TARGET_STATES
                    and k[:2] not in p.RESERVED and preds["2026:"+k]["state"]==p.TARGET_STATES[k[:2]]
                    for k in keys), "roster")
    donors = checked_matches(p.read(OUT/"match-lock.json"), {k for k,r in preds.items() if r["eligible"]})
    require(donors == lock["target_donors"] and donors.keys()=={k for k,r in preds.items() if r["matched"]},
            "donor identity")
    return keys, preds


def release(evidence, now):
    # Human-reviewed publication notice, never a calendar entry or projected date.
    url = urlsplit(evidence["url"])
    when = datetime.fromisoformat(evidence["published_utc"])
    require(url.scheme=="https" and url.netloc in {"www.nass.usda.gov","data.nass.usda.gov",
            "www.usda.gov","esmis.nal.usda.gov"} and url.path.strip("/") != ""
            and evidence["verified_published"] is True and evidence["crop_year"]==2026
            and evidence["product"]=="county corn grain yield" and when.tzinfo is not None
            and datetime(2027,1,1,tzinfo=timezone.utc)<=when<=now, "unverified release")
    return when


def edition(index, when, now):
    src = index["source"]
    day = date.fromisoformat(src["publication_date"])
    stamp = parsedate_to_datetime(src["last_modified"])
    require(index["schema_version"]==3 and index["product_name"]=="NASS county crop yields"
            and src["url"]==f"https://www.nass.usda.gov/datasets/qs.crops_{day:%Y%m%d}.txt.gz"
            and when.date()<=day<=now.date() and when<stamp<=datetime.fromisoformat(index["refreshed_at"])<=now,
            "stale or unverified bulk edition")
    return src


def blob(rev, path, receipt):
    content = BASE.bounded(f"{RAW}/{rev}/{path}", BASE.labels_v1.CAP)
    require(len(content)==receipt["size"] and
            sha1(f"blob {len(content)}\0".encode()+content).hexdigest()==receipt["sha"], "blob mismatch")
    return content


def mirror_revision():
    # A commit detail response may contain county-level patches. Read only
    # repository metadata and an exact Git ref before the inventory lock.
    repo = json.loads(BASE.bounded(API, 128 << 10))
    branch = repo["default_branch"]
    require(re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*", branch), "unexpected default branch")
    ref = json.loads(BASE.bounded(f"{API}/git/ref/heads/{branch}", 16 << 10))
    require(ref["ref"] == f"refs/heads/{branch}" and ref["object"]["type"] == "commit",
            "unexpected branch reference")
    rev = ref["object"]["sha"]
    require(re.fullmatch("[a-f0-9]{40}", rev), "revision")
    return rev


def pin(evidence_path):
    keys,_ = audit()
    require(not PIN.exists(), "already pinned")
    now = datetime.now(timezone.utc)
    evidence = p.read(evidence_path)
    when = release(evidence,now)
    notice = evidence_path.with_name("notice.bin")
    require(notice.stat().st_size>0 and p.digest(notice)==evidence["notice_sha256"], "notice identity")
    rev = mirror_revision()
    tree = json.loads(BASE.bounded(f"{API}/git/trees/{rev}?recursive=1",24<<20))
    require(tree["truncated"] is False, "partial tree")
    paths = {BASE.county_path(k) for k in keys} | {"scripts/refresh.py","data/index.json"}
    items = {r["path"]:{"sha":r["sha"],"size":r["size"]} for r in tree["tree"]
             if r["type"]=="blob" and r["path"] in paths}
    def fetch(name):
        return blob(rev,name,items[name])
    src = edition(json.loads(fetch("data/index.json")),when,now)
    require(sha256(fetch("scripts/refresh.py")).hexdigest()==PARSER, "mirror parser needs review")
    objects = {k:items.get(BASE.county_path(k)) for k in keys}
    DEST.mkdir(exist_ok=True)
    p.freeze(DEST/"notice.json",evidence)
    if not (DEST/"notice.bin").exists():
        (DEST/"notice.bin").write_bytes(notice.read_bytes())
    p.freeze(PIN,dict(release=evidence, captured=now.isoformat(), revision=rev, edition=src,
                      objects=objects, metadata={k:items[k] for k in ("scripts/refresh.py","data/index.json")},
                      forecasts=LOCK, pipeline=p.digest(Path(__file__)), parser=PARSER))
    print("Review the pinned metadata before scoring. SHA-256",p.digest(PIN))


def decide(preds, labels):
    require(labels.keys()<=preds.keys(), "off-roster outcomes")
    result = score.summarize(preds,labels)
    result.pop("passes",None)
    if result["status"]!="scored":
        return result
    penalties = {k:-v for k,v in result.pop("gains").items()}
    ci = {k:[-hi,-lo] for k,(lo,hi) in result.pop("conditional_intervals").items()}
    result.update(penalties=penalties,penalty_intervals=ci,decision="inconclusive")
    if all(penalties[k]>=.5 and ci[k][0]>0 for k in score.COMPARATORS):
        result["decision"]="replication"
    elif all(penalties[k]<=-.5 and ci[k][1]<0 for k in score.COMPARATORS):
        result["decision"]="contradiction"
    return result


def evaluate(digest):
    keys,preds = audit()
    require(p.digest(PIN)==digest, "reviewed pin required")
    pin = p.read(PIN)
    now = datetime.now(timezone.utc)
    when = release(pin["release"],now)
    require(pin["forecasts"]==LOCK and pin["pipeline"]==p.digest(Path(__file__))
            and pin["parser"]==PARSER and set(pin["objects"])==set(keys)
            and p.digest(DEST/"notice.bin")==pin["release"]["notice_sha256"]
            and when<datetime.fromisoformat(pin["captured"])<=now, "pre-outcome lock")
    rev = pin["revision"]
    require(re.fullmatch("[a-f0-9]{40}",rev), "revision")
    index = json.loads(blob(rev,"data/index.json",pin["metadata"]["data/index.json"]))
    require(edition(index,when,now)==pin["edition"], "edition changed")
    labels, hashes = {}, {}
    parser = BASE.labels_v1
    with patch.object(parser,"RELEASE",{2026:None}), patch.object(parser,"STATES",p.TARGET_STATES):
        for key in keys:
            receipt = pin["objects"][key]
            name = "2026:"+key
            if receipt is None:
                labels[name] = {"status":"absent_object"}
                continue
            content = blob(rev,BASE.county_path(key),receipt)
            row = parser.select(json.loads(content),key).get(name,{"status":"absent"})
            require(not isinstance(row.get("yield"),bool),"boolean yield")
            row.pop("first_release",None)
            labels[name] = row
            hashes[key] = sha256(content).hexdigest()
    path = DEST/"outcomes.json"
    p.freeze(path,dict(pin=digest,hashes=hashes,outcomes=labels))
    result = decide(preds,labels)
    p.freeze(DEST/"results.json",dict(outcomes=p.digest(path),operational=result))
    print(result["status"],result.get("decision",""))


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    sub = cli.add_subparsers(dest="stage",required=True)
    sub.add_parser("audit")
    sub.add_parser("pin").add_argument("evidence",type=Path)
    sub.add_parser("score").add_argument("digest")
    args = cli.parse_args()
    if args.stage=="audit":
        print(len(audit()[0]),"locked targets verified offline")
    elif args.stage=="pin":
        pin(args.evidence)
    else:
        evaluate(args.digest)
