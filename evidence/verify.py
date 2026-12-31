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


if __name__ == "__main__":
    main()
