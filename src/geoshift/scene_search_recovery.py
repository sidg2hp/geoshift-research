"""Recover the interrupted, registered scene-search cohort."""
import argparse
import hashlib
from pathlib import Path

from . import scene_search as search
from .imagery import key_for
from .pilot import read_private_json, write_private_json
from .qa_diagnostic import accepted_subset

ROOT = search.ROOT.with_name("scene-search-v1-recovery")
PROTOCOL = search.PROTOCOL.with_name("SCENE_SEARCH_RECOVERY.md")
CAP = 144 * 1024**2
SECONDS = 2880


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("register", "run"))
    args = parser.parse_args()
    rows, plan = search.roster()
    old = read_private_json(search.ROOT.name+"/manifest.json")
    old_reg = read_private_json(search.ROOT.name+"/registration.json")
    audit = read_private_json(search.ROOT.name+"/audit.json")
    accepted = accepted_subset(plan, rows, audit)
    saved = old["attempts"]
    if (old["status"] != "running" or old["catalog"]
            or old_reg["contract"]["code"] != digest(search.ROOT/"registered-program.py")
            or len(accepted) != 24 or sum("search" in v for v in saved.values()) != 5
            or not set(saved) <= {key_for(r) for r in accepted}):
        raise ValueError("previous checkpoint cannot support this recovery")
    files = ["manifest.json", "registration.json", "audit.json", "roster.json"]
    files.extend(str(p.relative_to(search.ROOT)) for p in sorted((search.ROOT/"selected").glob("*.json")))
    registration = {"inputs": {p: digest(search.ROOT/p) for p in files}, "contract": search.contract(),
                    "protocol": digest(PROTOCOL), "recovery": digest(Path(__file__)),
                    "asset_cap": CAP, "seconds": SECONDS}
    if args.step == "register":
        ROOT.mkdir()
        write_private_json(ROOT/"registration.json", registration)
    elif read_private_json(ROOT.name+"/registration.json") == registration:
        raise SystemExit(0 if search.run(accepted, target=ROOT, prior=old,
                                        asset_cap=CAP, seconds=SECONDS) else 1)
    else:
        raise ValueError("recovery registration drift")


if __name__ == "__main__":
    main()
