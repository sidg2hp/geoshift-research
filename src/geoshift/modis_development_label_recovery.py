"""Read the same pinned development outcome objects directly from GitHub."""
from base64 import b64decode
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha1, sha256
import json
from pathlib import Path
from urllib.request import Request, urlopen

from .modis_development_labels import OUT as ORIGINAL, REVISION, CAP, select, digest
from .modis_panel_preflight import STATES
from .modis_fusion_development import DEV
from .pilot import PRIVATE, write_private_json

OUT = PRIVATE / "modis-development-labels-v1-recovery"
PLAN = Path(__file__).resolve().parents[2] / "docs/DATED_CROP_DEVELOPMENT_LABEL_RECOVERY.md"
PROJECT = "https://api.github.com/repos/ProductOfAmerica/usda-county-yields/contents"


def fetch(key):
    if STATES[key[:2]] not in DEV:
        raise ValueError("reserve outcome request")
    relative = f"data/states/{key[:2]}/counties/{key[2:]}/corn.json"
    url = f"{PROJECT}/{relative}?ref={REVISION}"
    raw_path, receipt = OUT / f"{key}.json", OUT / f"{key}.receipt.json"
    if receipt.exists():
        saved = json.loads(receipt.read_text())
        if saved["url"] != url or saved["sha256"] != digest(raw_path):
            raise ValueError("outcome cache did not match its recovery receipt")
        return select(json.loads(raw_path.read_text()), key)
    request = Request(url, headers={"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"})
    with urlopen(request, timeout=20) as response:
        body = response.read(2 * CAP + 1)
        if response.status != 200 or response.geturl() != url or not 0 < len(body) <= 2 * CAP:
            raise ValueError("unexpected GitHub Contents response")
    file = json.loads(body)
    if file["type"] != "file" or file["path"] != relative or file["encoding"] != "base64":
        raise ValueError("unexpected immutable county object metadata")
    raw = b64decode("".join(file["content"].splitlines()), validate=True)
    object_id = sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
    if not 0 < len(raw) == file["size"] <= CAP or object_id != file["sha"]:
        raise ValueError("immutable county blob checksum or size mismatch")
    result = select(json.loads(raw), key)
    raw_path.write_bytes(raw)
    write_private_json(receipt, {"url": url, "blob": object_id, "bytes": len(raw), "sha256": digest(raw_path),
                                 "response_sha256": sha256(body).hexdigest()})
    return result


def main():
    initial = ORIGINAL / "registration.json"
    registration = json.loads(initial.read_bytes())
    keys = registration["county_keys"]
    if ((ORIGINAL / "outcomes.json").exists() or registration["revision"] != REVISION
            or len(keys) != 24 or len(set(keys)) != 24):
        raise ValueError("the initial dev-only outcome attempt is unavailable")
    source = Path(__file__).resolve().with_name("modis_development_labels.py")
    if registration["code"] != digest(source):
        raise ValueError("original outcome parser changed")
    contract = {"initial": digest(initial), "code": digest(Path(__file__)), "protocol": digest(PLAN),
                "keys": keys, "revision": REVISION}
    path = OUT / "registration.json"
    if not path.exists():
        write_private_json(path, contract)
    if json.loads(path.read_text()) != contract:
        raise ValueError("label recovery registration changed")
    with ThreadPoolExecutor(max_workers=4) as pool:
        outcomes = {name: entry for result in pool.map(fetch, keys) for name, entry in result.items()}
    counts = Counter((key[:4], STATES[key[5:7]], row["status"]) for key, row in outcomes.items())
    report = {":".join(group): size for group, size in sorted(counts.items())}
    write_private_json(OUT / "outcomes.json", {"outcomes": outcomes, "count": report, "registration": digest(path)})
    print(json.dumps(report, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
