-- PERF-009: Indexes to back up hot-path queries.
--
-- Idempotent: a helper procedure checks information_schema.statistics before
-- each CREATE INDEX, so re-running the migration is a no-op. MySQL does not
-- support `CREATE INDEX IF NOT EXISTS` (that is MariaDB/Postgres syntax), so
-- the procedure-based guard is the portable approach.
--
-- Apply with:
--   mysql -u<user> -p <db> < migrations/001_indexes.sql

DROP PROCEDURE IF EXISTS pz_add_index;
DELIMITER //
CREATE PROCEDURE pz_add_index(
    IN p_table   VARCHAR(64),
    IN p_index   VARCHAR(64),
    IN p_columns VARCHAR(255)
)
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.statistics
        WHERE table_schema = DATABASE()
          AND table_name   = p_table
          AND index_name   = p_index
    ) THEN
        SET @ddl = CONCAT('CREATE INDEX ', p_index, ' ON ', p_table, '(', p_columns, ')');
        PREPARE stmt FROM @ddl;
        EXECUTE stmt;
        DEALLOCATE PREPARE stmt;
    END IF;
END //
DELIMITER ;

CALL pz_add_index('users',                 'idx_users_uid',                       'uid');
-- Prefix only: the whole column (1500 utf8mb4 characters) is over InnoDB's
-- 3072-byte key limit, and that error would stop the script right here.
CALL pz_add_index('user_tokens',           'idx_user_tokens_token',               'user_token(768)');
CALL pz_add_index('rider_names',           'idx_rider_names_name',                'name');
CALL pz_add_index('team_names',            'idx_team_names_name',                 'name');
CALL pz_add_index('rider_memberships',     'idx_rider_memberships_comp_rider',    'competition_id, rider_id');
CALL pz_add_index('rider_inscriptions',    'idx_rider_inscriptions_membership',   'rider_membership_id');
CALL pz_add_index('points',                'idx_points_inscription_stage',        'rider_inscription_id, stage');
CALL pz_add_index('riders_poll',           'idx_riders_poll_membership_comp',     'user_membership_id, competition_id');
CALL pz_add_index('riders_poll',           'idx_riders_poll_inscription',         'rider_inscription_id');
CALL pz_add_index('questions_poll',        'idx_questions_poll_membership_comp',  'user_membership_id, competition_id');
CALL pz_add_index('answers',               'idx_answers_question',                'question_id');
CALL pz_add_index('questions',             'idx_questions_competition',           'competition_id');
CALL pz_add_index('penalties',             'idx_penalties_comp_league_user',      'competition_id, league_id, user_id');
CALL pz_add_index('user_memberships',      'idx_user_memberships_user_league',    'user_id, league_id');
CALL pz_add_index('rider_name_synonyms',   'idx_rider_name_synonyms_synonym',     'synonym');
CALL pz_add_index('team_name_synonyms',    'idx_team_name_synonyms_synonym',      'synonym');

DROP PROCEDURE pz_add_index;
