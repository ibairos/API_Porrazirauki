-- The captain of each lineup. Lineups saved before this have none, so the
-- points of past competitions stay as they were.
--
-- Run it BEFORE deploying the code that uses it. The code before it keeps
-- working with the new column, so going back needs no change here.
--
-- Idempotent, with the same kind of guard as 001_indexes.sql: MySQL has no
-- `ADD COLUMN IF NOT EXISTS`.
--
-- Apply with:
--   mysql -u<user> -p <db> < migrations/002_captain.sql

DROP PROCEDURE IF EXISTS pz_add_captain;
DELIMITER //
CREATE PROCEDURE pz_add_captain()
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = DATABASE()
          AND table_name   = 'riders_poll'
          AND column_name  = 'captain'
    ) THEN
        ALTER TABLE riders_poll ADD COLUMN captain BOOLEAN NOT NULL DEFAULT FALSE;
    END IF;
END //
DELIMITER ;

CALL pz_add_captain();

DROP PROCEDURE pz_add_captain;
