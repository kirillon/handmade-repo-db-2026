
BEGIN;
SET LOCAL search_path TO "goida-airlines";



WITH replaced AS (
    UPDATE Flight
    SET airplane_id = 202
    WHERE id = 4069
    RETURNING airplane_id, previous_airplane_id
)
SELECT previous_airplane_id, airplane_id
FROM replaced
ROLLBACK;

