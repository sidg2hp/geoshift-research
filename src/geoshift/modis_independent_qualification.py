"""Independent geographic replication. Replay the documentary stop without decoding any yields."""
from hashlib import file_digest, sha256
from pathlib import Path
import csv
from ast import literal_eval
from zipfile import ZipFile

from numpy.lib.format import read_magic, read_array_header_1_0

from . import modis_pivot_replication as p

OUT = p.OUT / "independent-geography-v1"
Q = OUT / "qualification"
REG = "b6cd8132d91576d7e158a91cec6f1018f92cab6070009c170127b45a4a04b4ff"


def digest(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def verify():
    path = OUT / "registration.json"
    if digest(path) != REG:
        raise ValueError("registration changed")
    reg = p.read(path)
    for name, expected in reg["files"].items():
        if digest(p.ROOT / name) != expected:
            raise ValueError(f"frozen input changed: {name}")
    states = reg["candidates"]
    source = set(p.read(p.OUT / "registration.json")["source_keys"])
    if (len(states) != 22 or states.keys() & (set(reg["excluded"]) | p.RESERVED)
            or len(source) != 108 or {k[:2] for k in source} != set(p.SOURCE_STATES)
            or states.keys() & p.SOURCE_STATES.keys()):
        raise ValueError("geography mismatch")
    return states, source


# These checksums bind the documentary review to this specific release.
FILES = {
    "README_USCrop.md": ("fc3f219b-6f91-4e89-80e6-2b2819ad7115",
                         "ff5ce731f783bf036e0d97d7b9683c6c0134e3cf738294030a34654276ec2c4e"),
    "column_names.csv": ("48ea206d-0f39-4eba-918a-dd25da5a17b5",
                         "7ba01c1b50d44325f1510584d8205d683c7161e782cc743db93bcc3249b83feb"),
    "combined_dataset_weekly.npz": ("8ada318e-3356-40d5-be29-2f02f7c8eb52",
                                    "f2d38c635ea88dcc972ac2cb857dcbdc81f488611be25b951d34f9c940a12882"),
}


def header(path):
    with ZipFile(path) as z:
        if z.namelist() != ["data.npy"]:
            raise ValueError("unexpected array inventory")
        with z.open("data.npy") as member:
            if read_magic(member) != (1, 0):
                raise ValueError("unexpected npy version")
            shape, fortran, dtype = read_array_header_1_0(member)
            if (shape, fortran, dtype.str) != ((124320, 6322), True, "<f8"):
                raise ValueError("unexpected array schema")
            if member.tell() + shape[0]*shape[1]*dtype.itemsize != z.getinfo("data.npy").file_size:
                raise ValueError("array size mismatch")
            return dict(shape=list(shape), fortran=fortran, dtype=dtype.str, header_bytes=member.tell())


def schema(path):
    with path.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    start = 0
    for row in rows:
        lo, hi = literal_eval(row["range"])
        if lo != start or hi < lo or hi-lo+1 != int(row["length"]):
            raise ValueError("non-contiguous dictionary")
        start = hi+1
    if start != 6322 or [r["var_name"] for r in rows[:3]] != ["fips", "year", "corn_yield"]:
        raise ValueError("unexpected column dictionary")
    return dict(groups=len(rows), width=start, field=rows[2])


def review(folder):
    files = {}
    for name, (bitstream, expected) in FILES.items():
        path = folder / name
        if digest(path) != expected:
            raise ValueError(f"unreviewed file: {name}")
        files[name] = dict(bitstream=bitstream, sha256=expected, bytes=path.stat().st_size)
    return dict(handle="1813/117262", issued="2025-07-07", files=files,
                array=header(folder / "combined_dataset_weekly.npz"),
                schema=schema(folder / "column_names.csv"))


def main():
    states, source = verify()
    inventory = review(Q)
    # Manual documentation finding, not a statistical test of the array.
    result = dict(registration_sha256=REG, audit_sha256=digest(Path(__file__)),
                  candidates=states, source_counties=len(source), inventory=inventory,
                  status="stopped_at_source_qualification",
                  reason="Raw observation status and corn grain yield in bu/acre not established",
                  roster_gate=None, pixel_gate=None, matching_gate=None, observed_gate=None,
                  outcome_access=False, reserve_access=False, scored=False)
    p.freeze(OUT / "qualification-lock.json", result)
    print(result["status"], result["reason"])


if __name__ == "__main__":
    main()
