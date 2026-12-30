"""Who wears each jersey of the league, and who won the last stage."""
import pytest

from app.helper.jerseys import GREEN_POINTS, get_day_winner, get_green_points, get_jerseys
from app.model import PlayerProgress, StageStandings


def standings(stages, **days):
    """standings([1, 2], ane=[10, 5]): what each player got in each stage, the best of the standings first."""
    return StageStandings(stages, [
        PlayerProgress(name, name, name, [], [sum(points[:index + 1]) for index in range(len(points))])
        for name, points in days.items()])


def wearers(stages, mountain_stages, **days):
    jerseys = get_jerseys(standings(stages, **days), mountain_stages)
    assert list(jerseys) == ["leader", "green", "mountain"]
    return tuple(jerseys.values())


def test_each_jersey_rewards_something_different():
    # Ane is ahead with one great day, Jon is second every day and Miren wins in the mountains.
    assert wearers([1, 2, 3, 4], [3], ane=[300, 0, 0, 0], jon=[70, 70, 70, 70], miren=[0, 0, 90, 0]) == (
        "ane", "jon", "miren")


def test_nobody_wears_two_jerseys():
    everything = dict(ane=[90, 90], jon=[50, 60], miren=[10, 20], leire=[5, 5])
    assert wearers([1, 2], [2], **everything) == ("ane", "jon", "miren")


def test_the_final_classifications_only_decide_the_leader():
    # Miren wins the race with them. Along the way, Ane was better than Jon every day.
    assert wearers([1, 2, 0], [2], miren=[0, 0, 900], ane=[20, 20, 0], jon=[10, 10, 500]) == ("miren", "ane", "jon")


def test_who_is_higher_in_the_standings_wins_a_tie():
    assert wearers([1, 2], [1, 2], ane=[99, 99], jon=[30, 20], miren=[20, 30]) == ("ane", "jon", "miren")


@pytest.mark.parametrize("mountain_stages", [None, [], [5]])
def test_there_is_no_mountain_jersey_before_the_first_mountain_stage(mountain_stages):
    assert wearers([1], mountain_stages, ane=[30], jon=[20], miren=[10]) == ("ane", "jon", None)


def test_a_jersey_needs_points():
    assert wearers([1], [1], ane=[30], jon=[0], miren=[0]) == ("ane", None, None)
    assert wearers([1], [1], ane=[30]) == ("ane", None, None)


def test_there_are_no_jerseys_before_the_start():
    assert wearers([], [1], ane=[], jon=[]) == (None, None, None)
    assert wearers([], [1]) == (None, None, None)


def test_a_race_that_only_has_the_final_point_has_no_jerseys():
    # A finished race without points: its only point is the standings.
    assert wearers([0], None, ane=[50], jon=[0]) == (None, None, None)


def test_green_points_go_to_the_first_ten_and_ties_share_them():
    assert get_green_points({"ane": 80, "jon": 80, "miren": 50, "leire": 0}) == {"ane": 25, "jon": 25, "miren": 16}
    day = {number: 100 - number for number in range(12)}
    assert list(get_green_points(day).values()) == list(GREEN_POINTS)


def test_the_winner_of_the_day_has_the_most_points_in_the_last_stage():
    assert get_day_winner(standings([1, 3], ane=[90, 10], jon=[0, 40], miren=[0, 5])) == {
        "stage": 3, "points": 40, "membershipIds": ["jon"]}
    assert get_day_winner(standings([1, 3], ane=[90, 40], jon=[0, 40]))["membershipIds"] == ["ane", "jon"]


def test_the_final_classifications_are_not_a_day():
    assert get_day_winner(standings([20, 21, 0], ane=[0, 7, 0], jon=[0, 3, 900])) == {
        "stage": 21, "points": 7, "membershipIds": ["ane"]}


@pytest.mark.parametrize("stages, days", [([], {}), ([], {"ane": []}), ([1], {}), ([1], {"ane": [0]}), ([0], {"ane": [5]})])
def test_a_day_without_points_has_no_winner(stages, days):
    assert get_day_winner(standings(stages, **days)) is None
