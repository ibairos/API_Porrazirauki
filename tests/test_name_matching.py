"""Suggestions for a name that the results spell differently: closest first."""
from app.database.repository import rider_name_repository, team_name_repository
from app.model import RiderSynonym, TeamSynonym


def test_suggests_the_closest_rider_first(mocker):
    mocker.patch.object(rider_name_repository, "DBAdapter")
    db = rider_name_repository.RiderNameRepository()
    names = ["Jonas VINGEGAARD", "Juan AYUSO PESQUERA", "Tadej POGAČAR"]
    known_names = {n: RiderSynonym(i, n) for i, n in enumerate(names)}

    suggestions = db.calculate_rider_synonyms("Juan AYUSO", known_names)
    # The same names serve for the next rider.
    db.calculate_rider_synonyms("Tadej POGACAR", known_names)

    assert suggestions[0].synonym == "Juan AYUSO PESQUERA"
    assert 1 > suggestions[0].distance > suggestions[1].distance


def test_suggests_the_closest_team_first(mocker):
    mocker.patch.object(team_name_repository, "DBAdapter")
    db = team_name_repository.TeamNameRepository()
    names = ["Movistar Team", "Team Visma | Lease a Bike", "UAE Team Emirates"]
    mocker.patch.object(db, "get_new_team_names", return_value={n: TeamSynonym(i, n) for i, n in enumerate(names)})

    assert db.calculate_team_synonyms("UAE Team Emirates - XRG", 2026)[0].synonym == "UAE Team Emirates"
