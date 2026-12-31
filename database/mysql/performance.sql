-- Run after data has loaded. Compare the plan and time with and without the index.
EXPLAIN ANALYZE SELECT * FROM readings IGNORE INDEX (machine_id)
  WHERE machine_id = 3 ORDER BY ts DESC LIMIT 60;
EXPLAIN ANALYZE SELECT * FROM readings WHERE machine_id = 3 ORDER BY ts DESC LIMIT 60;
-- Subquery: machines whose average health is below the fleet average.
SELECT machine_id, AVG(health) AS health FROM readings GROUP BY machine_id
HAVING AVG(health) < (SELECT AVG(health) FROM readings);
CALL machine_report(3);
