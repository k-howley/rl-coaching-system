import numpy as np
import pytest

from detectors.double_commit import (
    MAX_CAR_SPEED,
    MAX_COMMIT_DISTANCE,
    double_commit_risk,
    team_double_commit,
)


def test_both_close_and_both_fast_is_high_risk():
    assert double_commit_risk(0.0, MAX_CAR_SPEED) > 70


def test_second_player_far_and_slow_is_low_risk():
    assert double_commit_risk(MAX_COMMIT_DISTANCE, 0.0) < 30


def test_second_player_not_approaching_is_never_high_risk():
    """If one of the pair isn't driving at the ball, it isn't a double
    commit even when both are near it (e.g. one is shadowing)."""
    for gap in (0.0, 1000.0, 2000.0, MAX_COMMIT_DISTANCE):
        assert double_commit_risk(gap, 0.0) < 70, gap


def test_moving_away_counts_the_same_as_standing_still():
    assert double_commit_risk(500.0, -800.0) == double_commit_risk(500.0, 0.0)


def test_risk_rises_as_second_player_gets_closer_when_fast():
    scores = [double_commit_risk(gap, MAX_CAR_SPEED) for gap in np.linspace(MAX_COMMIT_DISTANCE, 0, 11)]
    assert all(a <= b + 5.0 for a, b in zip(scores, scores[1:]))


def test_risk_rises_with_approach_speed_when_close():
    scores = [double_commit_risk(0.0, speed) for speed in np.linspace(0, MAX_CAR_SPEED, 11)]
    assert all(a <= b + 5.0 for a, b in zip(scores, scores[1:]))


@pytest.mark.parametrize("gap", np.linspace(0, MAX_COMMIT_DISTANCE * 1.5, 7))
@pytest.mark.parametrize("speed", np.linspace(-MAX_CAR_SPEED, MAX_CAR_SPEED, 7))
def test_full_input_grid_never_raises_and_stays_in_range(gap, speed):
    assert 0.0 <= double_commit_risk(gap, speed) <= 100.0


# --- team_double_commit: picking the pair from a frame ---------------------

BALL = {"location": {"x": 0.0, "y": 0.0, "z": 93.0}}


def car(name, team, y, vy):
    """A car on the y axis moving along it at vy uu/s (the ball is at y=0)."""
    return {
        "player_name": name,
        "team": team,
        "rigid_body": {
            "location": {"x": 0.0, "y": y, "z": 17.0},
            "linear_velocity": {"x": 0.0, "y": vy, "z": 0.0},
        },
    }


def test_two_teammates_charging_the_ball_from_close_range_is_flagged():
    players = [car("A", 0, -500.0, 2000.0), car("B", 0, -700.0, 2000.0)]
    result = team_double_commit(players, BALL, team=0)
    assert result["risk"] > 50  # same flag threshold exposure tips use
    assert set(result["players"]) == {"A", "B"}


def test_one_player_challenging_while_teammate_backs_off_is_not_flagged():
    players = [car("A", 0, -500.0, 2000.0), car("B", 0, -700.0, -1500.0)]
    assert team_double_commit(players, BALL, team=0)["risk"] < 50


def test_opponents_are_ignored():
    players = [car("A", 0, -500.0, 2000.0), car("X", 1, 500.0, -2000.0)]
    assert team_double_commit(players, BALL, team=0) is None


def test_none_without_ball():
    players = [car("A", 0, -500.0, 2000.0), car("B", 0, -700.0, 2000.0)]
    assert team_double_commit(players, None, team=0) is None


def test_players_without_a_body_are_skipped():
    gone = {"player_name": "B", "team": 0, "rigid_body": None}
    assert team_double_commit([car("A", 0, -500.0, 2000.0), gone], BALL, team=0) is None


def test_3v3_picks_the_riskiest_pair():
    players = [
        car("A", 0, -500.0, 2000.0),   # charging
        car("B", 0, -600.0, 2000.0),   # also charging -> A+B is the double commit
        car("C", 0, -4000.0, -500.0),  # sitting back in net
    ]
    result = team_double_commit(players, BALL, team=0)
    assert set(result["players"]) == {"A", "B"}
