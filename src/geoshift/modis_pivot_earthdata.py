"""Recover only the seven provider-pinned MOD13Q1 granules via Earthdata Login."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import file_digest
from netrc import netrc
import os
from pathlib import Path
from subprocess import DEVNULL, run
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit

from . import modis_pivot_replication as pivot
from . import modis_pivot_source_recovery as recovery
from .modis_fresh_sources import freeze

OUT = recovery.OUT / "earthdata-originals"
HDF4_MAGIC = b"\x0e\x03\x13\x01"


def inventory():
    _, target = pivot.register()
    timing = pivot.read(pivot.OUT / "timing.json")["plan"]["2025"]
    cmr = pivot.read(recovery.OUT / "original-terra-cmr.json")["granules"]
    if set(timing) != target:
        raise ValueError("original granules must match the target roster")
    names = {item for row in timing.values() for item in row["items"] if item.startswith("MOD13Q1.A2025177.")}
    if len(names) != 7:
        raise ValueError("unexpected number of 2025 original granules")
    result = {}
    for name in sorted(names):
        record = cmr[name]
        urls = record["download_urls"]
        if record["status"] != "timely_insert" or len(urls) != 1:
            raise ValueError("original granule lacks a unique timely provider receipt")
        url = urlsplit(urls[0])
        if (url.scheme != "https" or url.netloc != "data.lpdaac.earthdatacloud.nasa.gov"
                or url.path != f"/lp-prod-protected/MOD13Q1.061/{name}/{name}.hdf" or url.query or url.fragment):
            raise ValueError("unexpected Earthdata host or granule path")
        description, = record["data_granule"]["ArchiveAndDistributionInformation"]
        if description["SizeUnit"] != "MB":
            raise ValueError("unexpected CMR archive size units")
        size = round(description["Size"] * 1024**2)
        if not 0 < size <= 300 * 1024**2:
            raise ValueError("granule is outside its transfer bound")
        result[name] = {"url": urls[0], "bytes": size, "provider_dates": record["provider_dates"],
                        "cmr_sha256": record["response_sha256"]}
    freeze(OUT / "inventory.json", result)
    return result


def validate(path, name, description):
    if path.stat().st_size != description["bytes"]:
        raise ValueError(f"Earthdata file size differs from CMR for {name}")
    with path.open("rb") as stream:
        if stream.read(4) != HDF4_MAGIC:
            raise ValueError(f"Earthdata response is not HDF4 for {name}")
        stream.seek(0)
        digest = file_digest(stream, "sha256").hexdigest()
    return {**description, "sha256": digest}


def credential():
    token = os.environ.get("EARTHDATA_TOKEN")
    if token:
        if any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._=-" for c in token):
            raise ValueError("unexpected Earthdata token format")
        return ["--config", "-"], f'header = "Authorization: Bearer {token}"\n'
    path = Path.home() / ".netrc"
    if path.is_file() and netrc(str(path)).authenticators("urs.earthdata.nasa.gov"):
        return ["--netrc-file", str(path)], ""
    raise PermissionError("No authorized Earthdata token or Earthdata Login netrc entry is available")


def recover(name, description):
    final = OUT / f"{name}.hdf"
    receipt = OUT / f"{name}.receipt.json"
    if not final.exists():
        browser = Path.home() / "Downloads" / final.name
        if browser.is_file():
            from shutil import copyfile

            with NamedTemporaryFile(dir=OUT, suffix=".partial") as pending:
                temporary = Path(pending.name)
                copyfile(browser, temporary)
                validate(temporary, name, description)
                os.link(temporary, final)
        else:
            options, config = credential()
            with NamedTemporaryFile(dir=OUT, suffix=".partial") as pending:
                temporary = Path(pending.name)
                completed = run(["curl", "--disable", "--fail", "--silent", "--location", "--max-redirs", "5",
                                 "--proto", "=https", "--proto-redir", "=https", "--connect-timeout", "20",
                                 "--max-time", "600", "--max-filesize", str(description["bytes"]),
                                 "--output", str(temporary), *options, description["url"]],
                                input=config, text=True, stdout=DEVNULL, stderr=DEVNULL)
                if completed.returncode:
                    raise RuntimeError(f"Earthdata transfer failed for {name} (curl {completed.returncode})")
                validate(temporary, name, description)
                os.link(temporary, final)
    freeze(receipt, validate(final, name, description))
    print(f"Verified HDF4 object receipt for {name}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("inventory", "recover"))
    args = parser.parse_args()
    assets = inventory()
    print(f"Registered {len(assets)} original granules, {sum(x['bytes'] for x in assets.values())} bytes", flush=True)
    if args.stage == "recover":
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(lambda item: recover(*item), assets.items()))


if __name__ == "__main__":
    main()
