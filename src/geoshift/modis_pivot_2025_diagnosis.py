"""Post-outcome diagnostics on the locked day-161 comparison."""
from collections import Counter, defaultdict
from math import isclose
from pathlib import Path
from statistics import mean

import numpy as np
from scipy.stats import spearmanr

from . import modis_pivot_alternative_score as trial

p, expert = trial.p, trial.expert
OUT = trial.SCORE / "diagnostic-v1"


def verify():
    lock = trial.SCORE / "forecast-lock.json"
    score = trial.SCORE / "results.json"
    outcomes = trial.SCORE / "fresh-outcomes/outcomes.json"
    tree = trial.SCORE / "fresh-outcomes/tree.json"
    pre = p.read(trial.SCORE / "pre-outcome-lock.json")
    forecasts, result = p.read(lock), p.read(score)
    if (pre != {"forecasts": p.digest(lock), "label_tree": p.digest(tree)}
            or result["outcomes"] != p.digest(outcomes)
            or any(p.digest(p.ROOT / k) != v for k, v in forecasts["files"].items())):
        raise ValueError("locked trial receipts changed")
    return forecasts, result, outcomes, (lock, score, tree)


def equal_state(cases, metrics):
    grouped = defaultdict(list)
    for state, row in cases:
        grouped[state].append(row)
    return {metric: mean(mean(r[metric] for r in rows) for rows in grouped.values()) for metric in metrics}


def swap_diagnostic(track, wx, rows, train, targets, donors, locked):
    weather = wx[track]
    predictions = {}

    def features(row, kind):
        item = rows[donors[row["id"]]] if kind == "donor" else row
        return [row["level"], *weather[row["id"]], *row["quality"], *item["image"]]

    image_contributions = []
    for fit_kind in ("own", "donor"):
        def training_features(row):
            return features(row, fit_kind)

        model = expert.fit(expert.ridge(), train, training_features, [r["yield"] - r["level"] for r in train])
        for test_kind in ("own", "donor"):
            def test_features(row):
                return features(row, test_kind)

            delta = expert.vector(model, targets, test_features)
            predictions[f"{fit_kind}_{test_kind}"] = {r["id"]: delta[r["id"]] + r["level"] for r in targets}
        if fit_kind == "own":
            scaler = model.steps[0][1]
            ridge = model.steps[1][1]
            for row in targets:
                values = np.asarray(features(row, "own"))[-15:]
                image_contributions.append((row["id"], float(np.dot((values - scaler.mean_[-15:]) /
                                                                   scaler.scale_[-15:], ridge.coef_[-15:]))))
    for key in predictions["own_own"]:
        if (not isclose(predictions["own_own"][key], locked[key]["aligned"], abs_tol=1e-9)
                or not isclose(predictions["donor_donor"][key], locked[key]["shuffle"], abs_tol=1e-9)):
            raise ValueError("post-outcome refits must reproduce both locked diagonal arms")
    return predictions, dict(image_contributions)


def diagnose(track, forecasts, result, outcome, wx, rows, train, targets, donors, prior_eligible):
    locked = forecasts["predictions"][track]
    swaps, contributions = swap_diagnostic(track, wx, rows, train, targets, donors, locked)
    states, detail = defaultdict(list), []
    for key, outcome_row in sorted(outcome.items()):
        if outcome_row["status"] != "observed" or not locked[key]["matched"]:
            continue
        observed = outcome_row["yield"]
        pred = locked[key]
        state = pred["state"]
        row = {"key": key, "state": state, "qa": rows[key]["quality"][0], "old_eligible": key[5:] in prior_eligible}
        row.update({k: abs(observed - v[key]) for k, v in swaps.items()})
        target_increment = observed - pred["recipient_only"]
        correction = pred["aligned"] - pred["recipient_only"]
        row["signed_correction"] = correction
        row["loss_change"] = abs(target_increment - correction) - abs(target_increment)
        row["placebo_gap"] = row["own_own"] - row["donor_donor"]
        row["own_image_component"] = contributions[key]
        row["centered_image_loss"] = abs(observed - (pred["aligned"] - contributions[key]))
        row["direction"] = ("away" if correction * target_increment < 0 else
                            "overshoot" if row["loss_change"] > 1e-9 else "helped_or_tied")
        states[state].append(row)
        detail.append(row)
    cases = [(row["state"], row) for row in detail]
    grid = equal_state(cases, list(swaps))
    for k, arm in (("own_own", "aligned"), ("donor_donor", "shuffle")):
        if not isclose(grid[k], result[track]["matched_only"][arm], abs_tol=1e-9):
            raise ValueError("diagnostic denominator differs from preregistration")
    effect_test = .5 * (grid["own_own"] - grid["own_donor"] + grid["donor_own"] - grid["donor_donor"])
    effect_train = .5 * (grid["own_own"] - grid["donor_own"] + grid["own_donor"] - grid["donor_donor"])
    categories = {direction: {"n": sum(r["direction"] == direction for r in detail),
                              "macro_contribution": mean(sum(r["loss_change"] for r in rs
                                                             if r["direction"] == direction) / len(rs)
                                                         for rs in states.values())}
                  for direction in ("away", "overshoot", "helped_or_tied")}
    coverage = {}
    for name, previous in (("previously_eligible", True), ("newly_eligible", False)):
        subset = [(s, r) for s, r in cases if r["old_eligible"] == previous]
        coverage[name] = {"count": len(subset), "states": len({s for s, _ in subset}),
                          "macro_gap_aligned_minus_placebo": equal_state(subset, ["placebo_gap"])["placebo_gap"]}
    qa_rho = float(spearmanr([r["qa"] for r in detail], [r["placebo_gap"] for r in detail]).statistic)
    return {"scored_count": len(detail), "fixed_fit_swap_mae": grid,
            "centered_image_mae": equal_state(cases, ["centered_image_loss"])["centered_image_loss"],
            "swap_decomposition": {"training": effect_train, "target": effect_test},
            "revisions_from_recipient": categories,
            "coverage_subsets": coverage, "qa_gap_spearman": qa_rho,
            "county_gap_counts": dict(Counter("aligned_worse" if r["placebo_gap"] > 1e-9 else
                                             "placebo_worse" if r["placebo_gap"] < -1e-9 else "tie"
                                             for r in detail)),
            "state_gaps": {s: mean(r["placebo_gap"] for r in rs) for s, rs in states.items()}}, detail


def main():
    forecasts, result, outcome_path, receipts = verify()
    source, target, locks = trial.gate()
    wx, rows, training, held, _, files = trial.load_features(source, target, locks)
    expected = {f"2025:{key}" for key in target}
    outcome = p.read(outcome_path)["outcomes"]
    if not outcome.keys() <= expected or any(key[5:7] in p.RESERVED for key in expected):
        raise ValueError("diagnosis would exceed the opened cohort")
    old = trial.qa.native.OUT
    original_pixels = [old / state / "2025.json" for state in p.TARGET_STATES.values()]
    prior_eligible = {k for path in original_pixels for k, row in p.read(path)["results"].items()
                      if row["status"] == "eligible"}
    donor = {**locks["source"]["donors"], **locks["target"]["donors"]}
    train = [r for r in training if r["id"] in locks["source"]["source_training"]]
    targets = [r for r in held if r["id"] in locks["target"]["donors"]]
    summary, details = {}, {}
    for track in trial.TRACKS:
        summary[track], details[track] = diagnose(track, forecasts, result, outcome, wx, rows, train,
                                                 targets, donor, prior_eligible)
    evidence = (*receipts, outcome_path, *files, *original_pixels, Path(__file__))
    trial.freeze(OUT / "results.json", {"files": {str(f.relative_to(p.ROOT)): p.digest(f) for f in evidence},
                                        "summary": summary, "matched_rows": details})
    print(summary)


if __name__ == "__main__":
    main()
