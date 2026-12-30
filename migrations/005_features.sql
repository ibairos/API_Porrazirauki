-- competitions.features: what each competition has, of the list in
-- app/common/rules.py ("QUESTIONS,CAPTAIN,JERSEYS"). NULL means the usual ones
-- of its kind of race.
--
-- The competitions until 2026 get the ones they were played with: no captain,
-- most combative rider or last rider. Until now the code took that from the year.
--
-- Run it BEFORE deploying the code that uses it. The code before it keeps
-- working with the new column, so going back needs no change here.
--
-- Idempotent, with the same kind of guard as 001_indexes.sql: MySQL has no
-- `ADD COLUMN IF NOT EXISTS`.
--
-- Apply with:
--   mysql -u<user> -p <db> < migrations/005_features.sql

DROP PROCEDURE IF EXISTS pz_add_features;
DELIMITER //
CREATE PROCEDURE pz_add_features()
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = DATABASE()
          AND table_name   = 'competitions'
          AND column_name  = 'features'
    ) THEN
        ALTER TABLE competitions ADD COLUMN features VARCHAR(200) NULL;
        UPDATE competitions SET features = 'QUESTIONS,FIRST_BASQUE,JERSEYS' WHERE year <= 2026;
    END IF;
END //
DELIMITER ;

CALL pz_add_features();
DROP PROCEDURE pz_add_features;
