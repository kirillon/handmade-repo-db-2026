BEGIN;
SET LOCAL search_path TO "goida-airlines";

CALL replace_flight_airplane(161, 10, NULL);

SELECT id, airplane_id, previous_airplane_id
FROM Flight
WHERE id = 161;
ROLLBACK;
