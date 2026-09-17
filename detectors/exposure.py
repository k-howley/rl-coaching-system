import numpy as np
import skfuzzy as fuzz

from features.field import FIELD_LENGTH

_DIST_UNIVERSE = np.linspace(0, FIELD_LENGTH, 101)
_THREAT_UNIVERSE = np.linspace(0, 1, 101)
_COVERED_UNIVERSE = np.linspace(0, 1, 101)
_EXPOSURE_UNIVERSE = np.linspace(0, 100, 101)

_DIST_TERMS = {
    "close": fuzz.trimf(_DIST_UNIVERSE, [0, 0, FIELD_LENGTH / 2]),
    "medium": fuzz.trimf(_DIST_UNIVERSE, [0, FIELD_LENGTH / 2, FIELD_LENGTH]),
    "far": fuzz.trimf(_DIST_UNIVERSE, [FIELD_LENGTH / 2, FIELD_LENGTH, FIELD_LENGTH]),
}
_THREAT_TERMS = {
    "low": fuzz.trimf(_THREAT_UNIVERSE, [0, 0, 0.5]),
    "medium": fuzz.trimf(_THREAT_UNIVERSE, [0, 0.5, 1]),
    "high": fuzz.trimf(_THREAT_UNIVERSE, [0.5, 1, 1]),
}
# has_teammate_covering is a crisp bool fed in as 0.0/1.0; these two sets are
# just linear complements of each other so a crisp input still maps cleanly.
_COVERED_TERMS = {
    "no": fuzz.trimf(_COVERED_UNIVERSE, [0, 0, 1]),
    "yes": fuzz.trimf(_COVERED_UNIVERSE, [0, 1, 1]),
}
_EXPOSURE_TERMS = {
    "low": fuzz.trimf(_EXPOSURE_UNIVERSE, [0, 0, 50]),
    "medium": fuzz.trimf(_EXPOSURE_UNIVERSE, [0, 50, 100]),
    "high": fuzz.trimf(_EXPOSURE_UNIVERSE, [50, 100, 100]),
}

# Complete decision table: (distance, ball_threat, teammate_covering) -> exposure.
# Intuition: low ball threat or being close to goal yourself is always safe
# (you/nobody needs covering). Once distance is medium/far AND the ball is
# genuinely threatening, having a teammate goal-side of you halves the risk.
_DECISION_TABLE = {
    ("close", "low", "no"): "low",
    ("close", "low", "yes"): "low",
    ("close", "medium", "no"): "low",
    ("close", "medium", "yes"): "low",
    ("close", "high", "no"): "low",
    ("close", "high", "yes"): "low",
    ("medium", "low", "no"): "low",
    ("medium", "low", "yes"): "low",
    ("medium", "medium", "no"): "medium",
    ("medium", "medium", "yes"): "low",
    ("medium", "high", "no"): "high",
    ("medium", "high", "yes"): "medium",
    ("far", "low", "no"): "low",
    ("far", "low", "yes"): "low",
    ("far", "medium", "no"): "medium",
    ("far", "medium", "yes"): "low",
    ("far", "high", "no"): "high",
    ("far", "high", "yes"): "medium",
}


def _memberships(value: float, universe: np.ndarray, terms: dict) -> dict:
    return {name: fuzz.interp_membership(universe, mf, value) for name, mf in terms.items()}


def exposure_score(distance_to_own_goal: float, ball_threat: float, has_teammate_covering: bool) -> float:
    """0-100 fuzzy positional-exposure score for one player at one frame."""
    distance_to_own_goal = min(max(distance_to_own_goal, 0.0), FIELD_LENGTH)
    ball_threat = min(max(ball_threat, 0.0), 1.0)
    covered_value = 1.0 if has_teammate_covering else 0.0

    dist_membership = _memberships(distance_to_own_goal, _DIST_UNIVERSE, _DIST_TERMS)
    threat_membership = _memberships(ball_threat, _THREAT_UNIVERSE, _THREAT_TERMS)
    covered_membership = _memberships(covered_value, _COVERED_UNIVERSE, _COVERED_TERMS)

    aggregate = np.zeros_like(_EXPOSURE_UNIVERSE)
    for (dist_term, threat_term, covered_term), exposure_term in _DECISION_TABLE.items():
        firing_strength = min(
            dist_membership[dist_term],
            threat_membership[threat_term],
            covered_membership[covered_term],
        )
        clipped = np.fmin(firing_strength, _EXPOSURE_TERMS[exposure_term])
        aggregate = np.fmax(aggregate, clipped)

    if not aggregate.any():
        return 0.0
    return float(fuzz.defuzz(_EXPOSURE_UNIVERSE, aggregate, "centroid"))
