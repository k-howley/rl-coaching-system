import numpy as np
import pytest

from detectors.boost_management import boost_risk


def test_high_boost_and_low_threat_is_low_risk():
    score = boost_risk(100.0, 0.0)
    assert score < 30


def test_low_boost_is_never_low_risk_regardless_of_threat():
    """Per the decision table, boost=low never maps to risk=low in any
    column - even with no ball threat, being stranded on empty is treated
    as at least a medium risk."""
    for threat in (0.0, 0.5, 1.0):
        score = boost_risk(0.0, threat)
        assert score > 30, (threat, score)


def test_low_boost_and_high_threat_is_high_risk():
    score = boost_risk(0.0, 1.0)
    assert score > 70


def test_high_boost_still_scores_some_risk_at_high_threat():
    """Deliberate design choice: (high, high) -> medium, not low - a full
    tank doesn't fully guarantee safety when threat is maximal."""
    score = boost_risk(100.0, 1.0)
    assert 30 < score < 70


def test_high_boost_high_threat_is_lower_risk_than_low_boost_high_threat():
    full_tank = boost_risk(100.0, 1.0)
    empty_tank = boost_risk(0.0, 1.0)
    assert full_tank < empty_tank


def test_risk_is_roughly_monotonic_in_threat_when_boost_is_low():
    """Not strictly monotonic point-by-point: overlapping threat terms that
    map to the same risk term (e.g. medium/high threat both -> high risk)
    can each fire at a partial, sub-1.0 strength right at their boundary,
    producing a small local dip even though the overall trend rises. A
    generous tolerance absorbs that known artifact without hiding a real
    regression (e.g. a broken decision table producing a large drop)."""
    scores = [boost_risk(0.0, threat) for threat in np.linspace(0, 1, 11)]
    assert all(a <= b + 5.0 for a, b in zip(scores, scores[1:]))


def test_risk_is_roughly_monotonic_in_threat_when_boost_is_high():
    scores = [boost_risk(100.0, threat) for threat in np.linspace(0, 1, 11)]
    assert all(a <= b + 5.0 for a, b in zip(scores, scores[1:]))


@pytest.mark.parametrize("boost", np.linspace(0, 100, 7))
@pytest.mark.parametrize("threat", np.linspace(0, 1, 7))
def test_full_input_grid_never_raises_and_stays_in_range(boost, threat):
    """Regression guard for the rule-coverage gap: an incomplete decision
    table causes defuzzification to raise/produce garbage for some inputs
    instead of returning a score."""
    score = boost_risk(boost, threat)
    assert 0.0 <= score <= 100.0
