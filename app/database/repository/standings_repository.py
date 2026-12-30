from collections import defaultdict
from typing import Optional

from app.database import DBAdapter
from app.model import Competition, PlayerProgress, StageStandings, StandingsItem
from app.common.captain import captain_bonus
from app.common.rules import FINAL_STAGE


class LineupProgress(object):
    """One player's lineup points, stage by stage."""

    def __init__(self):
        self.points: dict[int, int] = {}
        self.captain_points: dict[int, int] = {}
        self.captain_value: float = 0

    def after(self, stages: list[int]) -> int:
        """Lineup points with only these stages.

        The captain's bonus is rounded once, over all of them, as in the
        standings. Adding up rounded stages could end a few points away.
        """
        captain_points = sum(self.captain_points.get(stage, 0) for stage in stages)
        return sum(self.points.get(stage, 0) for stage in stages) + captain_bonus(captain_points, self.captain_value)


class StandingsRepository(object):
    """Standings from three aggregate queries, however many players or competitions.

    1. Each player's lineup points, value, number of riders and captain.
    2. Each player's question points, and how many questions they answered.
    3. Each player's penalties.

    Every query groups by competition too, so the Palmarés gets all of them at
    once instead of asking again for each one. Two more, for one competition,
    tell its stages apart.
    """

    def __init__(self):
        self.connection = DBAdapter().connection

    def get_standings(self, competition_code: str, league_id: int) -> list[StandingsItem]:
        # Not looked up by code: MySQL ignores case and a Python dict doesn't.
        return next(iter(self._get_standings(league_id, competition_code).values()), [])

    def get_all_standings(self, league_id: int) -> dict[str, list[StandingsItem]]:
        """The standings of every competition that has players, by competition code."""
        return self._get_standings(league_id)

    def get_stage_standings(self, competition: Competition, league_id: int) -> StageStandings:
        """Everyone's position and total points after each stage that gave points.

        Only lineups count along the way: nobody knows on which stage a
        question was decided. The last point of a finished competition is its
        standings, with questions and penalties.
        """
        standings = self.get_standings(competition.code, league_id)
        progress = self._get_progress(competition, league_id)
        stages = self._get_scored_stages(competition.code)
        finished = competition.state == "FINISHED" or FINAL_STAGE in stages
        stages = [stage for stage in stages if stage != FINAL_STAGE]

        positions: dict[int, list[int]] = defaultdict(list)
        points: dict[int, list[int]] = defaultdict(list)
        for index in range(len(stages)):
            after = {item.user_membership_id: progress[item.user_membership_id].after(stages[:index + 1])
                     for item in standings}
            for user_membership_id, position in self._positions(standings, after).items():
                positions[user_membership_id].append(position)
                points[user_membership_id].append(after[user_membership_id])
        if finished:
            stages.append(FINAL_STAGE)
            for item in standings:
                positions[item.user_membership_id].append(item.position)
                points[item.user_membership_id].append(item.points)
        return StageStandings(stages, [
            PlayerProgress(item.user_membership_id, item.user, item.uid,
                           positions[item.user_membership_id], points[item.user_membership_id])
            for item in standings])

    def get_previous_positions(self, competition: Competition, league_id: int,
                               standings: list[StandingsItem]) -> dict[int, int]:
        """By user_membership_id, where each player would be without the last stage.

        Only the stage is taken away, not the questions answered since then,
        so the difference is what that stage changed. Empty while there is
        nothing before it to compare with.
        """
        stages = self._get_scored_stages(competition.code)
        if len(stages) < 2:
            return {}
        progress = self._get_progress(competition, league_id)
        return self._positions(standings, {
            item.user_membership_id:
                item.points - item.lineup_points + progress[item.user_membership_id].after(stages[:-1])
            for item in standings})

    @staticmethod
    def _positions(standings: list[StandingsItem], points: dict[int, int]) -> dict[int, int]:
        """Positions with other points, in the same order as the standings: by name if they tie."""
        ranking = sorted(standings, key=lambda item: (-points[item.user_membership_id], item.user or ""))
        return {item.user_membership_id: index + 1 for index, item in enumerate(ranking)}

    def _get_scored_stages(self, competition_code: str) -> list[int]:
        """The stages with points, in the order they count. A cancelled one has none."""
        rows = self._rows(
            "SELECT DISTINCT p.stage AS stage "
            "FROM points p "
            "JOIN rider_inscriptions ri ON ri.id = p.rider_inscription_id "
            "JOIN rider_memberships rm ON rm.id = ri.rider_membership_id "
            "JOIN competitions c ON c.id = rm.competition_id "
            "WHERE TRUE {only_competition}",
            [], competition_code)
        return sorted((row["stage"] for row in rows), key=lambda stage: (stage == FINAL_STAGE, stage))

    def _get_progress(self, competition: Competition, league_id: int) -> dict[int, LineupProgress]:
        """By user_membership_id. Players whose riders have no points yet get an empty one."""
        rows = self._rows(
            "SELECT rp.user_membership_id AS user_membership_id, "
            "       p.stage AS stage, "
            "       SUM(p.points) AS points, "
            "       COALESCE(SUM(CASE WHEN rp.captain THEN p.points END), 0) AS captain_points, "
            "       MAX(CASE WHEN rp.captain THEN ri.value END) AS captain_value "
            "FROM user_memberships um "
            "JOIN riders_poll rp ON rp.user_membership_id = um.id "
            "JOIN rider_inscriptions ri ON ri.id = rp.rider_inscription_id "
            "JOIN points p ON p.rider_inscription_id = ri.id "
            "JOIN competitions c ON c.id = rp.competition_id "
            "WHERE um.league_id = %s {only_competition}"
            "GROUP BY rp.user_membership_id, p.stage",
            [league_id], competition.code)
        progress: dict[int, LineupProgress] = defaultdict(LineupProgress)
        for row in rows:
            player = progress[row["user_membership_id"]]
            player.points[row["stage"]] = int(row["points"])
            player.captain_points[row["stage"]] = int(row["captain_points"]) if competition.rules.captain else 0
            # Missing in the stages where the captain got nothing.
            if row["captain_value"] is not None:
                player.captain_value = float(row["captain_value"])
        return progress

    def _get_standings(self, league_id: int, competition_code: Optional[str] = None) -> dict[str, list[StandingsItem]]:
        question_totals = self._get_question_totals(league_id, competition_code)
        penalties = self._get_penalties(league_id, competition_code)

        standings: dict[str, list[StandingsItem]] = defaultdict(list)
        for row in self._get_lineup_totals(league_id, competition_code):
            code, rules = row["code"], Competition.from_db_object(row).rules
            right_answers, answered_count = question_totals.get((code, row["user_membership_id"]), (0, 0))
            questions_points = right_answers * rules.question
            penalty_points = penalties.get((code, row["user_id"]), 0)
            bonus = captain_bonus(int(row["captain_points"]), float(row["captain_value"])) if rules.captain else 0
            lineup_points = int(row["lineup_points"] or 0) + bonus
            standings[code].append(StandingsItem(
                position=0,
                user=row["username"],
                points=lineup_points + questions_points - penalty_points,
                value=float(row["lineup_value"] or 0),
                lineup_points=lineup_points,
                captain_bonus=bonus,
                questions_points=questions_points,
                penalty_points=penalty_points,
                answered_questions=answered_count > 0,
                complete_lineup=int(row["rider_count"] or 0) >= rules.team_size,
                user_membership_id=row["user_membership_id"],
                uid=row["uid"],
            ))

        for items in standings.values():
            # By name when the points are the same, so the order never changes between visits.
            items.sort(key=lambda item: (-item.points, item.user or ""))
            for index, item in enumerate(items):
                item.position = index + 1
        return standings

    def _get_lineup_totals(self, league_id: int, competition_code: Optional[str]) -> list[dict]:
        """One row per player and competition, for players with at least one rider in it."""
        return self._rows(
            "SELECT c.code AS code, "
            "       c.kind AS kind, "
            "       c.features AS features, "
            "       um.id AS user_membership_id, "
            "       um.user_id AS user_id, "
            "       users.name AS username, "
            "       users.uid AS uid, "
            "       COALESCE(SUM(ri.points), 0) AS lineup_points, "
            "       COALESCE(SUM(ri.value), 0)  AS lineup_value, "
            "       COUNT(rp.id) AS rider_count, "
            # One captain at most, so these are that rider's (0 if there is none).
            "       COALESCE(SUM(CASE WHEN rp.captain THEN ri.points END), 0) AS captain_points, "
            "       COALESCE(SUM(CASE WHEN rp.captain THEN ri.value END), 0)  AS captain_value "
            "FROM user_memberships um "
            "JOIN users ON users.id = um.user_id "
            "JOIN riders_poll rp ON rp.user_membership_id = um.id "
            "JOIN rider_inscriptions ri ON ri.id = rp.rider_inscription_id "
            "JOIN competitions c ON c.id = rp.competition_id "
            "WHERE um.league_id = %s {only_competition}"
            "GROUP BY c.code, c.kind, c.features, um.id, um.user_id, users.name, users.uid",
            [league_id], competition_code)

    def _get_question_totals(self, league_id: int, competition_code: Optional[str]) -> dict[tuple[str, int], tuple[int, int]]:
        """(right answers, answers) by (competition code, user_membership_id).

        An answer is right once the admin has answered the question. The
        number of answers only says whether they took part.
        """
        rows = self._rows(
            "SELECT c.code AS code, "
            "       qp.user_membership_id AS user_membership_id, "
            "       SUM(CASE WHEN q.state='ANSWERED' AND qp.answer=q.answer_id "
            "                THEN 1 ELSE 0 END) AS right_answers, "
            "       COUNT(*) AS answered_count "
            "FROM questions_poll qp "
            "JOIN questions q ON q.id = qp.question_id "
            "JOIN user_memberships um ON um.id = qp.user_membership_id "
            "JOIN competitions c ON c.id = qp.competition_id "
            "WHERE um.league_id = %s {only_competition}"
            "GROUP BY c.code, qp.user_membership_id",
            [league_id], competition_code)
        return {
            (row["code"], row["user_membership_id"]): (int(row["right_answers"]), int(row["answered_count"]))
            for row in rows
        }

    def _get_penalties(self, league_id: int, competition_code: Optional[str]) -> dict[tuple[str, int], int]:
        """Penalty points by (competition code, user_id)."""
        rows = self._rows(
            "SELECT c.code AS code, p.user_id AS user_id, SUM(p.points) AS points "
            "FROM penalties p "
            "JOIN competitions c ON c.id = p.competition_id "
            "WHERE p.league_id = %s {only_competition}"
            "GROUP BY c.code, p.user_id",
            [league_id], competition_code)
        return {(row["code"], row["user_id"]): int(row["points"]) for row in rows}

    def _rows(self, sql: str, params: list, competition_code: Optional[str]) -> list[dict]:
        only_competition = ""
        if competition_code is not None:
            only_competition = "AND c.code = %s "
            params = [*params, competition_code]
        with self.connection.cursor() as cursor:
            cursor.execute(sql.replace("{only_competition}", only_competition), params)
            return list(cursor.fetchall())
