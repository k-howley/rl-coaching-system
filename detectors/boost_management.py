import numpy as np
import skfuzzy as fuzz

_BOOST_UNIVERSE = np.linspace(0, 100, 101)
_THREAT_UNIVERSE = np.linspace(0, 1, 101)
_RISK_UNIVERSE = np.linspace(0, 100, 101)

_BOOST_TERMS = {
    "low": fuzz.trimf(_BOOST_UNIVERSE, [0, 0, 50]),
    "medium": fuzz.trimf(_BOOST_UNIVERSE, [0, 50, 100]),
    "high": fuzz.trimf(_BOOST_UNIVERSE, [50, 100, 100]),
}

_THREAT_TERMS = {
    "low": fuzz.trimf(_THREAT_UNIVERSE, [0, 0, 0.5]),
    "medium": fuzz.trimf(_THREAT_UNIVERSE, [0, 0.5, 1]),
    "high": fuzz.trimf(_THREAT_UNIVERSE, [0.5, 1, 1]),
}

_RISK_TERMS = {
    "low": fuzz.trimf(_RISK_UNIVERSE, [0, 0, 50]),
    "medium": fuzz.trimf(_RISK_UNIVERSE, [0, 50, 100]),
    "high": fuzz.trimf(_RISK_UNIVERSE, [50, 100, 100]),
}

_DECISION_TABLE = {
    ("low", "low"): "medium",
    ("low", "medium"): "high",
    ("low", "high"): "high",
    ("medium", "low"): "low",
    ("medium", "medium"): "medium",
    ("medium", "high"): "high",
    ("high", "low"): "low",
    ("high", "medium"): "low",
    ("high", "high"): "medium",
}

def _memberships(value: float, universe: np.ndarray, terms:dict) -> dict:
    return{name: fuzz.interp_membership(universe, mf, value) for name, mf in terms.items()}

def boost_risk(boost_percent: float, ball_threat: float) -> float:
    boost_percent = min(max(boost_percent, 0.0), 100.0)
    ball_threat = min(max(ball_threat, 0.0), 1.0)

    boost_membership = _memberships(boost_percent, _BOOST_UNIVERSE, _BOOST_TERMS)
    threat_membership = _memberships(ball_threat, _THREAT_UNIVERSE, _THREAT_TERMS)

    aggregate = np.zeros_like(_RISK_UNIVERSE)
    for (boost_term, threat_term), risk_term in _DECISION_TABLE.items():
        firing_strength = min(
            boost_membership[boost_term], 
            threat_membership[threat_term]
        )
        clipped = np.fmin(firing_strength, _RISK_TERMS[risk_term])
        aggregate = np.fmax(aggregate, clipped)

    if not aggregate.any():
        return 0.0
    return float(fuzz.defuzz(_RISK_UNIVERSE, aggregate, "centroid"))