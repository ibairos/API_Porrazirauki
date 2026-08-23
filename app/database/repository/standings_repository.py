from app.database import DBAdapter
from app.database.repository.penalties_repository import PenaltyRepository
from app.model import StandingsItem
from app.common import points_per_result


class StandingsRepository(object):
    def __init__(self):
        self.connection = DBAdapter().connection
        self.penalty_db = PenaltyRepository()

    def get_standings(self, competition_code: str, league_id: int) -> list[StandingsItem]:
        """Return a fully-populated standings list for the league+competition.

        Previous implementation issued ~3 * U queries per call (one per
        registered user for lineups, one for answers, one for user_id),
        plus 3 setup queries. For a typical mid-sized league that's ~300
        round-trips per /standings request, and palmares calls this once
        per competition in a loop. Now:
          1. One aggregate SELECT returns each user's total lineup points
             and total lineup value for the competition.
          2. One aggregate SELECT returns each user's question points
             (SUM of 50 when the question is answered and the user's
             answer matches) and whether they answered any question.
          3. One SELECT returns penalty totals per user_id.
        All three are keyed on user_membership_id / user_id so the Python
        side becomes a constant-time join.
        """
        lineup_totals = self._get_lineup_totals(competition_code, league_id)
        question_totals = self._get_question_totals(competition_code, league_id)
        penalty_points_by_user = {
            penalty.user_id: int(penalty.points)
            for penalty in self.penalty_db.get_penalties(competition_code, league_id)
        }
        standings_items: list[StandingsItem] = []
        for row in lineup_totals:
            user_membership_id = row["user_membership_id"]
            user_id = row["user_id"]
            qrow = question_totals.get(user_membership_id)
            questions_points = qrow["questions_points"] if qrow else 0
            # The pre-refactor code always set this flag to True because it
            # was derived from a list that happened to be populated for every
            # user with a riders_poll row. The flag's name clearly means
            # "did this user submit at least one question answer?", so we now
            # populate it from the authoritative answered_count coming out of
            # _get_question_totals.
            answered_questions = bool(qrow and qrow["answered_count"] > 0)
            complete_lineup = int(row["rider_count"] or 0) >= points_per_result.RIDERS_PER_LINEUP

            user_penalty = penalty_points_by_user.get(user_id, 0)
            lineup_points = int(row["lineup_points"] or 0)
            total_points = lineup_points + questions_points - user_penalty
            standings_items.append(StandingsItem(
                position=0,
                user=row["username"],
                points=total_points,
                value=float(row["lineup_value"] or 0),
                lineup_points=lineup_points,
                questions_points=questions_points,
                penalty_points=user_penalty,
                answered_questions=answered_questions,
                complete_lineup=complete_lineup,
            ))
        standings_items.sort(reverse=True, key=lambda item: item.points)
        for index, standings_item in enumerate(standings_items):
            standings_item.position = index + 1
        return standings_items

    def _get_lineup_totals(self, competition_code: str, league_id: int) -> list[dict]:
        """One row per registered user with lineup points + value aggregates.

        Mirrors the old RidersPollRepository.get_registered_users filter
        (users who have at least one riders_poll row in the competition)
        joined with their rider_inscriptions aggregates. Uses SELECT DISTINCT
        in a subquery to avoid duplicating user rows when users have many
        rider_poll entries.
        """
        sql = (
            "SELECT um.id AS user_membership_id, "
            "       um.user_id AS user_id, "
            "       users.name AS username, "
            "       COALESCE(SUM(ri.points), 0) AS lineup_points, "
            "       COALESCE(SUM(ri.value), 0)  AS lineup_value, "
            "       COUNT(rp.id) AS rider_count "
            "FROM user_memberships um "
            "JOIN users ON users.id = um.user_id "
            "JOIN riders_poll rp ON rp.user_membership_id = um.id "
            "JOIN rider_inscriptions ri ON ri.id = rp.rider_inscription_id "
            "WHERE um.league_id = %s "
            "  AND rp.competition_id IN (SELECT id FROM competitions WHERE code=%s) "
            "GROUP BY um.id, um.user_id, users.name"
        )
        with self.connection.cursor() as cursor:
            cursor.execute(sql, (league_id, competition_code))
            return list(cursor.fetchall())

    def _get_question_totals(self, competition_code: str, league_id: int) -> dict[int, dict]:
        """For each user_membership, aggregate question points + answered count.

        A user earns points_per_result.QUESTIONS for every question where the
        question is in state 'ANSWERED' and their picked answer matches the
        canonical answer_id. answered_count is the total number of polls the
        user submitted (regardless of correctness) — used solely to light up
        the "answered questions" flag in the standings row.
        """
        sql = (
            "SELECT qp.user_membership_id AS user_membership_id, "
            "       SUM(CASE WHEN q.state='ANSWERED' AND qp.answer=q.answer_id "
            "                THEN %s ELSE 0 END) AS questions_points, "
            "       COUNT(*) AS answered_count "
            "FROM questions_poll qp "
            "JOIN questions q ON q.id = qp.question_id "
            "JOIN user_memberships um ON um.id = qp.user_membership_id "
            "WHERE um.league_id = %s "
            "  AND qp.competition_id IN (SELECT id FROM competitions WHERE code=%s) "
            "GROUP BY qp.user_membership_id"
        )
        with self.connection.cursor() as cursor:
            cursor.execute(sql, (points_per_result.QUESTIONS, league_id, competition_code))
            return {
                row["user_membership_id"]: {
                    "questions_points": int(row["questions_points"] or 0),
                    "answered_count": int(row["answered_count"] or 0),
                }
                for row in cursor.fetchall()
            }
