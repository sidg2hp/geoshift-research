"""Mao with source-supported overrides based on predicted absolute loss."""
from collections import Counter

import numpy as np
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.preprocessing import StandardScaler

from . import modis_fresh_router as previous


def fit_mao(pairs):
    features = previous.prior_router.x_full
    scaler = StandardScaler()
    z = scaler.fit_transform([features(*pair) for pair in pairs])
    anchor_error = [abs(r["yield"] - a) for r, a, _ in pairs]
    image_error = [abs(r["yield"] - b) for r, _, b in pairs]
    model = LogisticRegression(C=.1, max_iter=1000, random_state=731)
    model.fit(np.vstack([z, z]), np.repeat([0, 1], len(z)), sample_weight=image_error + anchor_error)
    return scaler, model


def mao_probability(model, pair):
    scaler, logistic = model
    return float(logistic.predict_proba(scaler.transform([previous.prior_router.x_full(*pair)]))[0, 1])


def gain_features(row, anchor, image):
    return previous.features(row, anchor, image) + [anchor, abs(image - anchor)]


def fit_override(pairs):
    support = previous.fit_stability(pairs)
    gains = np.asarray([abs(r["yield"] - b) - abs(r["yield"] - a) for r, a, b in pairs])
    gains = np.clip(gains, -40, 40)
    states = np.asarray([r["state"] for r, _, _ in pairs])
    x = np.asarray([gain_features(*pair) for pair in pairs])
    models = {}
    for held_state in sorted(set(states)):
        keep = states != held_state
        counts = Counter(states[keep])
        weights = np.asarray([keep.sum() / (len(counts) * counts[s]) for s in states[keep]])
        scaler = StandardScaler().fit(x[keep], sample_weight=weights)
        ridge = Ridge(alpha=10).fit(scaler.transform(x[keep]), gains[keep], sample_weight=weights)
        models[held_state] = scaler, ridge
    return support, models


def choose(model, pair, mao_fuses):
    support, replicates = model
    _, admitted, _ = previous.stability_route(support, pair)
    if admitted < 4:
        return mao_fuses, admitted, None
    x = [gain_features(*pair)]
    direction = 1 if mao_fuses else -1
    margin = min(direction * float(ridge.predict(scaler.transform(x))[0])
                 for scaler, ridge in replicates.values())
    return (not mao_fuses if margin > 2 else mao_fuses), admitted, margin
