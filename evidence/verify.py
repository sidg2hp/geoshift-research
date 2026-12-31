"""Recompute equal-state errors and missing-yield bounds using aggregate evidence only."""
import json
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent


def check(condition):
    if not condition:
        raise ValueError("aggregate evidence mismatch")


def main():
    data = json.loads((ROOT / "operational-2025.json").read_text())
    rows = data["states"]
    check(len(rows) == 10 and set(rows) == set(data["counts"]) == set(data["missing"]))
    check(list(map(sum, zip(*data["counts"].values()))) == [120, 22, 80, 72, 98, 58])
    for cohort in ("matched_only", "all_observed"):
        for arm in ("anchor", "recipient_only", "shuffle", "aligned", "always_fuse", "mao"):
            print(cohort, arm, round(mean(r[cohort][arm] for r in rows.values()), 2))
    for i, arm in enumerate(("shuffle", "recipient_only"), start=1):
        gaps, centers, radii = [], [], []
        for state, r in rows.items():
            total, observed, matched = data["counts"][state][-3:]
            n = r["matched"]
            check(n == matched and observed == r["observed"] and total == n + data["missing"][state][0])
            gap = r["matched_only"]["aligned"] - r["matched_only"][arm]
            gaps.append(gap)
            centers.append(gap * n / total)
            radii.append(data["missing"][state][i] / total)
        values = [round(v, 2) for v in (mean(gaps), mean(centers)-mean(radii), mean(centers)+mean(radii))]
        check(values == ([3.08, 1.61, 3.61] if i == 1 else [2.22, .18, 3.24]))
        print("aligned minus", arm, "observed, lower, upper", values)
    variants = json.loads((ROOT / "architecture-2024.json").read_text())
    check(set(variants) == {"ridge", "extra_trees", "rbf", "boosting"})
    for model, result in variants.items():
        check((result["observed"], result["states"]) == (58, 9))
        for control, contrast in result["contrasts"].items():
            check(abs(result["mae"]["aligned"]-result["mae"][control]-contrast["penalty"]) < 1e-10)
        print(model, "aligned minus donor", round(result["contrasts"]["shuffle"]["penalty"], 2))


    current = json.loads((ROOT / "architecture-2025.json").read_text())
    check(current.keys() == variants.keys())
    baseline = current["ridge"]["shuffle"]["penalty"]
    for name, record in current.items():
        states = record["states"]
        check(states.keys() == rows.keys())
        for arm, value in record["mae"].items():
            check(abs(value - mean(r[arm] for r in states.values())) < 1e-9)
            if name == "ridge":
                check(all(abs(r[arm]-rows[s]["matched_only"][arm]) < 1e-9 for s,r in states.items()))
        for arm in ("shuffle", "recipient_only"):
            gaps = [r["aligned"]-r[arm] for r in states.values()]
            check(abs(mean(gaps)-record[arm]["penalty"]) < 1e-9)
            check(sum(g > 0 for g in gaps) == record[arm]["positive_states"])
        gap = record["shuffle"]["penalty"]
        check(abs(gap-baseline-record["donor_change_vs_ridge"]["penalty"]) < 1e-9)
        low, high = record["target_bounds"]
        check(low <= gap <= high)
        if name == "ridge":
            check(low > 0 and record["joint_bounds"][0] > 0)
        else:
            check(high < 0 and record["joint_bounds"][0] < 0 < record["joint_bounds"][1])
            check((record["shuffle"]["interval"][1] < 0) == (name == "rbf"))
        print("2025", name, "aligned minus donor", round(gap, 2))


if __name__ == "__main__":
    main()
