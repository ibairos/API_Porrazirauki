-- Two columns:
--
-- * competitions.starts_at: when a competition starts by itself, in UTC. Empty
--   means that the admin starts it by hand, as in every earlier one.
-- * user_tokens.last_used: the last visit of each session, so that the ones
--   nobody uses can end. Existing sessions start counting today.
--
-- Run it BEFORE deploying the code that uses it. The code before it keeps
-- working with the new columns, so going back needs no change here.
--
-- Idempotent, with the same kind of guard as 001_indexes.sql: MySQL has no
-- `ADD COLUMN IF NOT EXISTS`.
--
-- Apply with:
--   mysql -u<user> -p <db> < migrations/003_start_time_and_sessions.sql

DROP PROCEDURE IF EXISTS pz_add_column;
DELIMITER //
CREATE PROCEDURE pz_add_column(
    IN p_table      VARCHAR(64),
    IN p_column     VARCHAR(64),
    IN p_definition VARCHAR(255)
)
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = DATABASE()
          AND table_name   = p_table
          AND column_name  = p_column
    ) THEN
        SET @ddl = CONCAT('ALTER TABLE ', p_table, ' ADD COLUMN ', p_column, ' ', p_definition);
        PREPARE stmt FROM @ddl;
        EXECUTE stmt;
        DEALLOCATE PREPARE stmt;
    END IF;
END //
DELIMITER ;

CALL pz_add_column('competitions', 'starts_at', 'DATETIME NULL');
CALL pz_add_column('user_tokens',  'last_used', 'DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP');

DROP PROCEDURE pz_add_column;
