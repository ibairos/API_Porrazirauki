-- competitions.points_updated_at: the last time that anything changed the
-- standings of the competition, in UTC. NULL means not since this exists, and
-- then the page only says which stage the points get to.
--
-- Run it BEFORE deploying the code that uses it. The code before it keeps
-- working with the new column, so going back needs no change here.
--
-- Idempotent, with the same kind of guard as 001_indexes.sql: MySQL has no
-- `ADD COLUMN IF NOT EXISTS`.
--
-- Apply with:
--   mysql -u<user> -p <db> < migrations/006_points_updated_at.sql

DROP PROCEDURE IF EXISTS pz_add_points_updated_at;
DELIMITER //
CREATE PROCEDURE pz_add_points_updated_at()
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = DATABASE()
          AND table_name   = 'competitions'
          AND column_name  = 'points_updated_at'
    ) THEN
        ALTER TABLE competitions ADD COLUMN points_updated_at DATETIME NULL;
    END IF;
END //
DELIMITER ;

CALL pz_add_points_updated_at();
DROP PROCEDURE pz_add_points_updated_at;
