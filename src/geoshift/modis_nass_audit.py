"""Post-screen checks. Only historical source estimates enter the vintage comparison."""
from functools import lru_cache
from statistics import median
from . import modis_nass_geography as n


def capacity(keys, points, levels):
    # Enumerate permutations with fixed points, caching equivalent suffixes.
    @lru_cache(None)
    def solve(i, used):
        if i == len(keys):
            return 0
        a = keys[i]
        options = []
        for j, b in enumerate(keys):
            if used & (1 << j):
                continue
            if a == b or (50000 <= points[a].distance(points[b]) <= 250000
                          and abs(levels[a] - levels[b]) <= 35):
                options.append(int(a != b) + solve(i + 1, used | (1 << j)))
        return max(options, default=-100)
    return solve(0, 0)


def audit():
    states, source, registration = n.register()
    data = n.p.read(n.OUT / "history.json")
    screen = n.p.read(n.OUT / "roster-screen.json")
    if (screen["registration"] != registration or screen["history_sha256"] != n.prior.digest(n.OUT / "history.json")
            or data["registration"] != registration or screen["gate"] or screen["outcomes_opened"]):
        raise ValueError("expected a locked, stopped screen")
    r = data["records"]
    if any(not set(row) <= n.YEARS or len(row) < 3 or (k not in source and k[:2] not in states)
           for k, row in r.items()):
        raise ValueError("unexpected historical scope")
    levels = {k:median(row.values()) for k,row in r.items()}
    _, geo = n.p.inputs.boundaries(set(r)-source)
    for code, state in states.items():
        pts = {k:g.representative_point() for k,g in geo.items() if k[:2] == code}
        keys, count = n.select(pts, levels, state)
        if count != screen["states"][state]["potential"] or capacity(keys,pts,levels) != count:
            raise ValueError("capacity discrepancy")

    paths = n.p.previous.history_assets()[:4]
    ref = n.p.previous.study.historical_levels(source,paths)
    diffs = [abs(levels[k]-v) for k,v in ref.items() if k in levels]
    annual = []
    for path in paths:
        for row in n.p.previous.study.rows(path.read_bytes()):
            k = row["state_ansi"].zfill(2)+row["county_ansi"].zfill(3)
            if k not in source or path.stem not in r.get(k,{}):
                continue
            if [row[c] for c in ("commodity_desc","reference_period_desc","domain_desc","source_desc","agg_level_desc","year")] != ["CORN","YEAR","TOTAL","SURVEY","COUNTY",path.stem]:
                continue
            x = float(row["YIELD, MEASURED IN BU / ACRE"])
            annual.append(abs(x-r[k][path.stem]))
    result = dict(registration=registration,capacity_verified=True, source_medians=len(diffs),
                  median_equal=sum(x<1e-7 for x in diffs), median_absolute_difference=median(diffs),
                  shared_years=len(annual), within_rounding=sum(x <= .0005/.0628+1e-9 for x in annual),
                  largest_annual_difference=max(annual), maximum_states_before_spacing=sum(
                      s["history"]>=8 for s in screen["states"].values()))
    n.p.freeze(n.OUT/"posthoc-audit.json",result)
    print(result)


if __name__ == "__main__":
    audit()
