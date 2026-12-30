-- Three columns:
--
-- * competitions.kind: which rules a competition has, a key of
--   app/common/rules.py. Every earlier one is a grand tour.
-- * competitions.mountain_stages: "3,6,10", for the mountain jersey. NULL until
--   its first stage is scored, or the admin types them.
-- * points.combative: the points of the most combative rider of a stage, who
--   can be known days after the rest and is then added on its own.
--
-- And the mountain stages of the competitions until 2026, from Wikipedia. They
-- change nobody's points.
--
-- Run it BEFORE deploying the code that uses it. The code before it keeps
-- working with the new columns, so going back needs no change here.
--
-- Idempotent, with the same kind of guard as 001_indexes.sql: MySQL has no
-- `ADD COLUMN IF NOT EXISTS`.
--
-- Apply with:
--   mysql -u<user> -p <db> < migrations/004_kinds_of_race.sql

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

CALL pz_add_column('competitions', 'kind',            'VARCHAR(20) NOT NULL DEFAULT ''GRAND_TOUR''');
CALL pz_add_column('competitions', 'mountain_stages', 'VARCHAR(100) NULL');
CALL pz_add_column('points',       'combative',       'BOOLEAN NOT NULL DEFAULT FALSE');

DROP PROCEDURE pz_add_column;

UPDATE competitions
SET mountain_stages = CASE code
    WHEN 'giro_d_italia_2023'   THEN '7,13,15,16,18,19'
    WHEN 'tour_de_france_2023'  THEN '1,2,5,6,9,10,12,13,14,15,17,19,20'
    WHEN 'vuelta_a_espana_2023' THEN '3,6,8,9,13,14,17,18'
    WHEN 'giro_d_italia_2024'   THEN '8,15,16,17,20'
    WHEN 'tour_de_france_2024'  THEN '4,11,14,15,17,19,20'
    WHEN 'vuelta_a_espana_2024' THEN '4,6,8,9,10,11,13,14,15,16,17,18,20'
    WHEN 'giro_d_italia_2025'   THEN '7,11,15,16,17,19,20'
    WHEN 'tour_de_france_2025'  THEN '10,12,14,16,18,19'
    WHEN 'vuelta_a_espana_2025' THEN '3,4,6,7,11,12,13,14,15,16,17,20'
    WHEN 'giro_d_italia_2026'   THEN '7,14,16,19,20'
    WHEN 'tour_de_france_2026'  THEN '3,6,10,14,15,18,19,20'
    WHEN 'vuelta_a_espana_2026' THEN '3,4,6,7,9,12,13,14,15,20'
END
WHERE mountain_stages IS NULL;
