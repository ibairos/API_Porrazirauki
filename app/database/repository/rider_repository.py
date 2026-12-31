from app.database import DBAdapter, commit as db_commit, transaction
from app.database.repository.competition_repository import CompetitionRepository
from app.database.repository.exception import RiderMembershipNotFoundException, RiderNotFoundException, \
    RiderInscriptionNotFoundException
from app.database.repository.rider_name_repository import RiderNameRepository
from app.database.repository.riders_poll_repository import RidersPollRepository
from app.database.repository.team_repository import TeamRepository
from app.model import Competition, Rider
from app.model import RiderAndSynonyms, RidersPreview
from app.utils.plain import plain


class RiderRepository(object):
    def __init__(self):
        self.connection = DBAdapter().connection
        self.team_db = TeamRepository()
        self.rider_name_db = RiderNameRepository()
        self.polls_db = RidersPollRepository()
        self.competitions_db = CompetitionRepository()

    def get_riders_by_competition_and_user(self, uid: str, competition: Competition, league_id: int) -> list[Rider]:
        all_riders = self.get_riders_by_competition(competition.code)
        selected_riders = self.get_selected_riders(uid, competition.code, league_id)
        for rider in all_riders:
            if rider.rider_id in selected_riders:
                rider.selected = True
                rider.captain = competition.rules.captain and selected_riders[rider.rider_id]
        return all_riders

    def get_riders_by_competition(self, competition_code: str) -> list[Rider]:
        """The most expensive first and, as many cost the same, by name: otherwise those change places every time."""
        with self.connection.cursor() as cursor:
            sql = "SELECT riders.id as rider_id, riders.rider_name_id as rider_name_id, " \
                  "rider_names.name as name, team_names.name as team, " \
                  "riders.country as country, riders.img as img, riders.link as link, " \
                  "rider_inscriptions.value as value, rider_inscriptions.points as points, " \
                  "rider_inscriptions.ideal as ideal " \
                  "FROM riders JOIN rider_names JOIN teams JOIN team_names JOIN rider_memberships JOIN rider_inscriptions " \
                  "ON (" \
                  "  riders.rider_name_id=rider_names.id " \
                  "  AND teams.team_name_id=team_names.id " \
                  "  AND riders.id=rider_memberships.rider_id " \
                  "  AND rider_memberships.team_id=teams.id " \
                  "  AND rider_inscriptions.rider_membership_id=rider_memberships.id" \
                  ") " \
                  "WHERE rider_memberships.competition_id IN (SELECT id FROM competitions WHERE code=%s)"
            cursor.execute(sql, (competition_code,))
            riders = map(lambda r: Rider.from_db_object(r), cursor.fetchall())
            # Not in the query: for the database, É comes after Z.
            return sorted(riders, key=lambda rider: (-rider.value, plain(rider.name)))

    def get_all_riders(self) -> list[Rider]:
        with self.connection.cursor() as cursor:
            sql = "SELECT riders.id as rider_id, riders.rider_name_id as rider_name_id, " \
                  "rider_names.name as name, team_names.name as team, " \
                  "riders.country as country, riders.img as img, riders.link as link " \
                  "FROM riders JOIN rider_names JOIN teams JOIN team_names JOIN rider_memberships " \
                  "ON (" \
                  "  riders.rider_name_id=rider_names.id " \
                  "  AND teams.team_name_id=team_names.id " \
                  "  AND riders.id=rider_memberships.rider_id " \
                  "  AND rider_memberships.team_id=teams.id " \
                  ") " \
                  "ORDER BY rider_id DESC"
            cursor.execute(sql)
            return list(map(lambda r: Rider.from_db_object(r), cursor.fetchall()))

    def get_all_rider_entities(self) -> list[Rider]:
        """Every rider entity, independent of competition membership.

        get_all_riders INNER JOINs teams/rider_memberships, so a rider created
        by POST /riders — which deliberately creates no membership — is
        invisible there. Admin screens need to see those riders (and their
        rider_name_id, to attach synonyms), so this query joins rider_names
        only. team/value/points come back as None.
        """
        with self.connection.cursor() as cursor:
            sql = "SELECT riders.id as rider_id, riders.rider_name_id as rider_name_id, " \
                  "rider_names.name as name, " \
                  "riders.country as country, riders.img as img, riders.link as link " \
                  "FROM riders JOIN rider_names ON riders.rider_name_id=rider_names.id " \
                  "ORDER BY rider_id DESC"
            cursor.execute(sql)
            return list(map(lambda r: Rider.from_db_object(r), cursor.fetchall()))

    def get_selected_riders(self, uid: str, competition_code: str, league_id: int) -> dict[int, bool]:
        """Whether each rider of the user's lineup is its captain, by rider id."""
        with self.connection.cursor() as cursor:
            sql = "SELECT riders.id as id, riders_poll.captain as captain " \
                  "FROM riders JOIN riders_poll JOIN rider_memberships JOIN rider_inscriptions " \
                  "ON (" \
                  "  riders.id=rider_memberships.rider_id " \
                  "  AND rider_inscriptions.rider_membership_id=rider_memberships.id " \
                  "  AND riders_poll.rider_inscription_id=rider_inscriptions.id" \
                  ") " \
                  "WHERE " \
                  "  riders_poll.competition_id IN (SELECT id FROM competitions WHERE code=%s) " \
                  "  AND riders_poll.user_membership_id " \
                  "    IN (SELECT id FROM user_memberships WHERE user_id IN (SELECT id FROM users WHERE uid=%s) AND league_id=%s)"
            cursor.execute(sql, (competition_code, uid, league_id))
            return {row["id"]: bool(row["captain"]) for row in cursor.fetchall()}

    def add_riders(self, competition_code: str, riders: list[Rider]) -> None:
        """Make these the riders of the competition, all of them or none.

        Those who were already in it keep their value and team. Those who aren't
        on the list leave it, and the lineups they were in.
        """
        with transaction():
            # Two at the same time would both find a rider missing and add them twice, and nobody could pick them.
            self.competitions_db.lock_competition(competition_code)
            new_rider_ids = set()
            competition_year = self.competitions_db.get_competition(competition_code).year
            for rider in riders:
                team_id = self.team_db.get_team_id_from_name_and_year(rider.team, competition_year)
                try:
                    rider_id = self.get_rider_id_from_name(rider.name)
                except RiderNotFoundException:
                    rider_id = self.create_rider(rider)
                new_rider_ids.add(rider_id)
                try:
                    membership_id = self.team_db.get_rider_membership_id(rider_id, competition_code)
                except RiderMembershipNotFoundException:
                    membership_id = self.team_db.add_rider_membership(rider_id, team_id, competition_code)
                try:
                    self.get_rider_inscription_id(membership_id)
                except RiderInscriptionNotFoundException:
                    self.register_rider_for_competition(membership_id, rider.value)
            old_riders = [rider for rider in self.get_riders_by_competition(competition_code)
                          if rider.rider_id not in new_rider_ids]
            self.deregister_riders(old_riders, competition_code)

    def preview_riders(self, competition_code: str, riders: list[Rider]) -> RidersPreview:
        """What ``add_riders`` would do with the list. Nothing is written."""
        registered = {rider.rider_id: rider for rider in self.get_riders_by_competition(competition_code)}
        listed: dict[int, Rider] = {}
        unknown: dict[str, Rider] = {}
        for rider in riders:
            try:
                listed.setdefault(self.get_rider_id_from_name(rider.name), rider)
            except RiderNotFoundException:
                unknown[rider.name] = rider
        lineups = self.polls_db.count_lineups_by_rider(competition_code)
        return RidersPreview(
            new=[rider for rider_id, rider in listed.items() if rider_id not in registered],
            kept=[(rider, listed[rider_id]) for rider_id, rider in registered.items() if rider_id in listed],
            removed=[(rider, lineups.get(rider_id, 0)) for rider_id, rider in registered.items()
                     if rider_id not in listed],
            unknown_riders=self.get_missing_synonyms(list(unknown.values())),
            unknown_teams=self.team_db.get_missing_synonyms(sorted({rider.team for rider in riders}), competition_code))

    def get_rider_id_from_name(self, rider_name: str) -> int:
        with self.connection.cursor() as cursor:
            sql = "SELECT riders.id as id " \
                  "FROM riders JOIN rider_names " \
                  "ON (riders.rider_name_id=rider_names.id) " \
                  "WHERE rider_names.name=%s"
            cursor.execute(sql, (rider_name,))
            preferred_name_result = cursor.fetchone()
            if preferred_name_result is not None:
                return preferred_name_result["id"]
            sql = "SELECT riders.id as id " \
                  "FROM riders JOIN rider_names JOIN rider_name_synonyms " \
                  "ON (" \
                  "  riders.rider_name_id=rider_names.id " \
                  "  AND rider_names.id=rider_name_synonyms.preferred_name_id" \
                  ") " \
                  "WHERE rider_name_synonyms.synonym=%s"
            cursor.execute(sql, (rider_name,))
            synonym_result = cursor.fetchone()
            if synonym_result is not None:
                return synonym_result["id"]
            raise RiderNotFoundException("Rider not found by name: {name}".format(name=rider_name))

    def get_synonyms(self) -> dict[int, list[str]]:
        """Every synonym, by rider_names.id."""
        with self.connection.cursor() as cursor:
            cursor.execute("SELECT preferred_name_id, synonym FROM rider_name_synonyms")
            synonyms: dict[int, list[str]] = {}
            for row in cursor.fetchall():
                synonyms.setdefault(row["preferred_name_id"], []).append(row["synonym"])
            return synonyms

    def register_rider_for_competition(self, membership_id: int, rider_value: float) -> None:
        with self.connection.cursor() as cursor:
            sql = "INSERT INTO rider_inscriptions (rider_membership_id, value, points, ideal) " \
                  "VALUES (%s, %s, 0, FALSE)"
            cursor.execute(sql, (membership_id, rider_value))
            db_commit(self.connection)
    
    def get_rider_inscription_id(self, membership_id: int) -> int:
        with self.connection.cursor() as cursor:
            sql = "SELECT id FROM rider_inscriptions WHERE rider_membership_id=%s"
            cursor.execute(sql, (membership_id,))
            inscription_id = cursor.fetchone()
            if inscription_id is None:
                raise RiderInscriptionNotFoundException(
                    "Rider inscription not found for membership {membership_id}".format(membership_id=membership_id))
            return inscription_id["id"]

    def create_rider(self, rider: Rider) -> int:
        """Create the rider entity: a rider_names row (if needed) + a riders row.

        Both INSERTs share one transaction and a single commit. The previous
        version committed inside create_rider_name and again for the riders
        INSERT, so a failure between the two left an orphan rider_names row —
        which get_rider_id_from_name can never see, since it INNER JOINs
        riders. An existing name row is reused rather than duplicated, because
        rider_names.name carries no UNIQUE constraint.
        """
        with self.connection.cursor() as cursor:
            rider_name_id = self.rider_name_db.get_rider_name_id(rider.name)
            if rider_name_id is None:
                cursor.execute("INSERT INTO rider_names (name) VALUES (%s)", (rider.name,))
                rider_name_id = cursor.lastrowid
            sql = "INSERT INTO riders (rider_name_id, country, img, link) VALUES (%s, %s, %s, %s)"
            cursor.execute(sql, (rider_name_id, rider.country, rider.img, rider.link))
            db_commit(self.connection)
            return cursor.lastrowid

    def create_rider_if_absent(self, rider: Rider) -> int:
        try:
            return self.get_rider_id_from_name(rider.name)
        except RiderNotFoundException:
            return self.create_rider(rider)

    def get_missing_synonyms(self, riders: list[Rider]) -> list[RiderAndSynonyms]:
        rider_synonyms = list()
        known_names = None
        for rider in riders:
            try:
                self.get_rider_id_from_name(rider.name)
            except RiderNotFoundException:
                # Over 2,000 names: read once, however many riders are missing.
                known_names = known_names or self.rider_name_db.get_new_rider_names()
                synonyms = self.rider_name_db.calculate_rider_synonyms(rider.name, known_names)
                rider_synonyms.append(RiderAndSynonyms(rider.name, synonyms))
        return rider_synonyms

    def assert_rider_and_team_names_present(self, riders: list[Rider], competition_code: str) -> None:
        competition_year = self.competitions_db.get_competition(competition_code).year
        for rider in riders:
            self.get_rider_id_from_name(rider.name)
            self.team_db.get_team_id_from_name_and_year(rider.team, competition_year)

    def change_riders_country(self, riders: list[Rider]) -> None:
        with self.connection.cursor() as cursor:
            for rider in riders:
                sql = "UPDATE riders SET country=%s WHERE id=%s"
                cursor.execute(sql, (rider.country, rider.rider_id))
            self.connection.commit()

    def deregister_riders(self, riders: list[Rider], competition_code: str) -> None:
        for rider in riders:
            membership_id = self.team_db.get_rider_membership_id(rider.rider_id, competition_code)
            inscription_id = self.get_rider_inscription_id(membership_id)
            self.polls_db.delete_rider_inscription_polls(inscription_id)
            self.delete_rider_inscription(inscription_id)
            self.team_db.delete_rider_membership(membership_id)

    def delete_rider_inscription(self, rider_inscription_id: int) -> None:
        with self.connection.cursor() as cursor:
            sql = "DELETE FROM rider_inscriptions WHERE id=%s"
            cursor.execute(sql, (rider_inscription_id,))
            db_commit(self.connection)

    def set_ideal_riders(self, riders: list[Rider], competition_code: str) -> None:
        """Mark the given riders as ideal in one shot.

        Previous implementation resolved membership id and inscription id
        per-rider with two extra round-trips, then issued one UPDATE per
        rider — 3 * N queries for the ideal-team batch.

        Now: one SELECT resolves every (rider_id) -> inscription_id for the
        competition in a single query, then a single UPDATE ... WHERE id IN (...)
        flips the ideal flag for all of them. Riders whose inscription can't
        be resolved are skipped, matching the pre-refactor behaviour of the
        inner lookup raising early and the outer call failing.
        """
        if not riders:
            return
        rider_ids = [rider.rider_id for rider in riders]
        placeholders = ", ".join(["%s"] * len(rider_ids))
        with self.connection.cursor() as cursor:
            resolve_sql = (
                "SELECT rider_inscriptions.id AS inscription_id "
                "FROM rider_inscriptions "
                "JOIN rider_memberships ON rider_memberships.id = rider_inscriptions.rider_membership_id "
                f"WHERE rider_memberships.rider_id IN ({placeholders}) "
                "AND rider_memberships.competition_id IN (SELECT id FROM competitions WHERE code=%s)"
            )
            cursor.execute(resolve_sql, (*rider_ids, competition_code))
            inscription_ids = [row["inscription_id"] for row in cursor.fetchall()]
            if not inscription_ids:
                return
            update_placeholders = ", ".join(["%s"] * len(inscription_ids))
            cursor.execute(
                f"UPDATE rider_inscriptions SET ideal=TRUE WHERE id IN ({update_placeholders})",
                tuple(inscription_ids),
            )
            db_commit(self.connection)

    def unset_ideal_riders(self, competition_code: str) -> None:
        with self.connection.cursor() as cursor:
            sql = "UPDATE rider_inscriptions JOIN rider_memberships " \
                  "ON rider_inscriptions.rider_membership_id = rider_memberships.id " \
                  "SET rider_inscriptions.ideal=FALSE " \
                  "WHERE rider_memberships.competition_id IN (SELECT id FROM competitions WHERE code=%s)"
            cursor.execute(sql, (competition_code,))
            db_commit(self.connection)
