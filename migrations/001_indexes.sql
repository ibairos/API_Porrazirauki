-- PERF-009: Indexes to back up hot-path queries.
--
-- Safe to apply online on the existing DB: pure CREATE INDEX, no schema change
-- on existing columns. MySQL 5.7+/8.0 syntax. If your MySQL doesn't support
-- `CREATE INDEX IF NOT EXISTS` (pre-8.0.29), wrap each statement in a
-- conditional procedure or let the server error on re-apply and ignore.
--
-- Apply with:
--   mysql -u<user> -p <db> < migrations/001_indexes.sql

CREATE INDEX IF NOT EXISTS idx_users_uid                       ON users(uid);
CREATE INDEX IF NOT EXISTS idx_user_tokens_token               ON user_tokens(user_token);
CREATE INDEX IF NOT EXISTS idx_rider_names_name                ON rider_names(name);
CREATE INDEX IF NOT EXISTS idx_team_names_name                 ON team_names(name);
CREATE INDEX IF NOT EXISTS idx_rider_memberships_comp_rider    ON rider_memberships(competition_id, rider_id);
CREATE INDEX IF NOT EXISTS idx_rider_inscriptions_membership   ON rider_inscriptions(rider_membership_id);
CREATE INDEX IF NOT EXISTS idx_points_inscription_stage        ON points(rider_inscription_id, stage);
CREATE INDEX IF NOT EXISTS idx_riders_poll_membership_comp     ON riders_poll(user_membership_id, competition_id);
CREATE INDEX IF NOT EXISTS idx_riders_poll_inscription         ON riders_poll(rider_inscription_id);
CREATE INDEX IF NOT EXISTS idx_questions_poll_membership_comp  ON questions_poll(user_membership_id, competition_id);
CREATE INDEX IF NOT EXISTS idx_answers_question                ON answers(question_id);
CREATE INDEX IF NOT EXISTS idx_questions_competition           ON questions(competition_id);
CREATE INDEX IF NOT EXISTS idx_penalties_comp_league_user      ON penalties(competition_id, league_id, user_id);
CREATE INDEX IF NOT EXISTS idx_user_memberships_user_league    ON user_memberships(user_id, league_id);
CREATE INDEX IF NOT EXISTS idx_rider_name_synonyms_synonym     ON rider_name_synonyms(synonym);
CREATE INDEX IF NOT EXISTS idx_team_name_synonyms_synonym      ON team_name_synonyms(synonym);
