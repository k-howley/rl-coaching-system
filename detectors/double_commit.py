"""Double commit: two teammates going for the same ball at the same time.

Looks at the two players on a team who are closest to the ball. If BOTH are
close to it AND both are driving at it, they are likely to collide or both
miss, leaving the net open. The fuzzy inputs are taken from the "less
committed" of the two (the larger distance, the slower approach), because a
double commit needs both players to be committing, not just one.
"""

from itertools import combinations
from typing import Optional

import numpy as np
import skfuzzy as fuzz

from features.kinematics import approach_speed
from features.vectors import distance

# Supersonic speed in Rocket League; nothing on the field drives faster.
MAX_CAR_SPEED = 2300.0
# Beyond this the second player is too far away to be challenging the ball.
MAX_COMMIT_DISTANCE = 3000.0

_DIST_UNIVERSE = np.linspace(0, MAX_COMMIT_DISTANCE, 101)
_APPROACH_UNIVERSE = np.linspace(0, MAX_CAR_SPEED, 101)
_RISK_UNIVERSE = np.linspace(0, 100, 101)

_DIST_TERMS = {
    "close": fuzz.trimf(_DIST_UNIVERSE, [0, 0, 1000]),
    "medium": fuzz.trimf(_DIST_UNIVERSE, [0, 1000, 2000]),
    "far": fuzz.trimf(_DIST_UNIVERSE, [1000, 2000, MAX_COMMIT_DISTANCE]),
}
_APPROACH_TERMS = {
    "slow": fuzz.trimf(_APPROACH_UNIVERSE, [0, 0, MAX_CAR_SPEED / 2]),
    "medium": fuzz.trimf(_APPROACH_UNIVERSE, [0, MAX_CAR_SPEED / 2, MAX_CAR_SPEED]),
    "fast": fuzz.trimf(_APPROACH_UNIVERSE, [MAX_CAR_SPEED / 2, MAX_CAR_SPEED, MAX_CAR_SPEED]),
}
_RISK_TERMS = {
    "low": fuzz.trimf(_RISK_UNIVERSE, [0, 0, 50]),
    "medium": fuzz.trimf(_RISK_UNIVERSE, [0, 50, 100]),
    "high": fuzz.trimf(_RISK_UNIVERSE, [50, 100, 100]),
}

# (second player's distance to ball, second player's approach speed) -> risk.
# "Second player" = the less committed of the pair, see module docstring.
_DECISION_TABLE = {
    ("close", "slow"): "medium",
    ("close", "medium"): "high",
    ("close", "fast"): "high",
    ("medium", "slow"): "low",
    ("medium", "medium"): "medium",
    ("medium", "fast"): "high",
    ("far", "slow"): "low",
    ("far", "medium"): "low",
    ("far", "fast"): "medium",
}


def _memberships(value: float, universe: np.ndarray, terms: dict) -> dict:
    return {name: fuzz.interp_membership(universe, mf, value) for name, mf in terms.items()}


def double_commit_risk(second_distance_to_ball: float, second_approach_speed: float) -> float:
    """0-100 fuzzy double-commit risk for one pair of teammates at one frame.

    Inputs describe the LESS committed of the two players: the larger of
    their two distances to the ball and the smaller of their two approach
    speeds. Moving away from the ball (negative approach) counts as 0.
    """
    second_distance_to_ball = min(max(second_distance_to_ball, 0.0), MAX_COMMIT_DISTANCE)
    second_approach_speed = min(max(second_approach_speed, 0.0), MAX_CAR_SPEED)

    dist_membership = _memberships(second_distance_to_ball, _DIST_UNIVERSE, _DIST_TERMS)
    approach_membership = _memberships(second_approach_speed, _APPROACH_UNIVERSE, _APPROACH_TERMS)

    aggregate = np.zeros_like(_RISK_UNIVERSE)
    for (dist_term, approach_term), risk_term in _DECISION_TABLE.items():
        firing_strength = min(dist_membership[dist_term], approach_membership[approach_term])
        clipped = np.fmin(firing_strength, _RISK_TERMS[risk_term])
        aggregate = np.fmax(aggregate, clipped)

    if not aggregate.any():
        return 0.0
    return float(fuzz.defuzz(_RISK_UNIVERSE, aggregate, "centroid"))


def team_double_commit(players: list[dict], ball: Optional[dict], team: int) -> Optional[dict]:
    """Worst double-commit pair on one team at one frame.

    Checks every pair of teammates (one pair in 2v2, three in 3v3) and
    returns {"players": (name, name), "risk": score, "distance": ...,
    "approach": ...} for the riskiest pair, or None if the team has fewer
    than two players with known positions and velocities, or the ball is
    unknown.
    """
    if ball is None:
        return None
    candidates = []
    for player in players:
        if player["team"] != team or player["rigid_body"] is None:
            continue
        closing = approach_speed(player["rigid_body"], ball["location"])
        if closing is None:
            continue
        gap = distance(player["rigid_body"]["location"], ball["location"])
        candidates.append((player["player_name"], gap, closing))

    worst = None
    for (name_a, gap_a, closing_a), (name_b, gap_b, closing_b) in combinations(candidates, 2):
        second_distance = max(gap_a, gap_b)
        second_approach = min(closing_a, closing_b)
        risk = double_commit_risk(second_distance, second_approach)
        if worst is None or risk > worst["risk"]:
            worst = {
                "players": (name_a, name_b),
                "risk": risk,
                "distance": second_distance,
                "approach": second_approach,
            }
    return worst
