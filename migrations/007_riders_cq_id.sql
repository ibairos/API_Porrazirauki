-- riders.cq_id: the number of the rider in CQ Ranking. The season tool knows
-- riders by it, whatever happens to their name, and no two riders have the
-- same one. NULL means that the tool hasn't found the rider yet.
--
-- The riders that came from CQ Ranking have it in their link already.
--
-- Run it BEFORE deploying the code that uses it. The code before it keeps
-- working with the new column, so going back needs no change here.
--
-- Idempotent, with the same kind of guard as 001_indexes.sql: MySQL has no
-- `ADD COLUMN IF NOT EXISTS`.
--
-- Apply with:
--   mysql -u<user> -p <db> < migrations/007_riders_cq_id.sql

DROP PROCEDURE IF EXISTS pz_add_riders_cq_id;
DELIMITER //
CREATE PROCEDURE pz_add_riders_cq_id()
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = DATABASE()
          AND table_name   = 'riders'
          AND column_name  = 'cq_id'
    ) THEN
        ALTER TABLE riders ADD COLUMN cq_id INT NULL, ADD UNIQUE INDEX cq_id (cq_id);
        UPDATE riders SET cq_id = SUBSTRING_INDEX(link, 'riderid=', -1)
        WHERE link LIKE '%cqranking.com%riderid=%';
    END IF;
END //
DELIMITER ;

CALL pz_add_riders_cq_id();
DROP PROCEDURE pz_add_riders_cq_id;
