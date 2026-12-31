"""Pure synthetic validation after external authentication of evidence."""
from dataclasses import dataclass
from datetime import date, datetime, time, timezone
import re

from .pilot import utc_datetime


@dataclass(frozen=True)
class Observation:
    asset_id: str
    sha256: str
    observed_public_utc: str
    kind: str


def establishes_exact_availability(required, observations, t0):
    """Require authenticated, exact, public asset observations before UTC t0.

    This predicate does not authenticate evidence, inspect timestamps embedded
    in catalogue fields, consult sources or claim completeness. Its caller
    must supply observations checked against a separately trusted archive.
    """
    cutoff = datetime.combine(date.fromisoformat(t0),time.min,timezone.utc)
    if not required or any(not k or not isinstance(digest,str)
                          or re.fullmatch("[0-9a-f]{64}",digest) is None
                          for k,digest in required.items()):
        return False
    proven = set()
    for proof in observations:
        if (proof.kind!="public_exact_asset_capture" or proof.asset_id not in required
                or proof.sha256!=required[proof.asset_id]):
            continue
        try:
            observed = utc_datetime(proof.observed_public_utc)
        except (ValueError,TypeError,AttributeError):
            continue
        if observed < cutoff:
            proven.add(proof.asset_id)
    return proven == required.keys()
