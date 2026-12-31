"""Apply the frozen input checks to the extended development-only crop roster."""
import argparse
import json
from pathlib import Path

from . import modis_established_inputs as inputs
from .modis_geographic_extension import ADDED, OUT as ROSTER, PLAN
from .pilot import PRIVATE, write_private_json

OUT = PRIVATE / "modis-extended-inputs-v2"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=("weather", "timing"))
    args = parser.parse_args()
    path = ROSTER / "results.json"
    result = json.loads(path.read_text())
    keys = {key for state in result["by_state"].values() for key in state["selected"]}
    if result["status"] != "frozen" or len(keys) != 108:
        raise ValueError("extended development source cohort incomplete")
    contract = {"roster": inputs.digest(path), "protocol": inputs.digest(PLAN), "code": inputs.digest(Path(__file__)),
                "input_checks": inputs.digest(Path(inputs.__file__)), "years": list(inputs.YEARS),
                "keys": sorted(keys)}
    registration = OUT / "registration.json"
    if not registration.exists():
        write_private_json(registration, contract)
    if json.loads(registration.read_text()) != contract:
        raise ValueError("extended input preflight registration changed")
    inputs.OUT = OUT
    inputs.metadata.STATES.update(ADDED)
    if args.kind == "timing":
        inputs.timing(keys)
    else:
        inputs.weather(keys)


if __name__ == "__main__":
    main()
