SET search_path TO "goida-airlines";

CREATE OR REPLACE PROCEDURE replace_flight_airplane(
    IN p_flight_id integer,
    IN p_new_airplane_id integer,
    OUT tickets_to_reassign bigint
)
LANGUAGE plpgsql
SET search_path TO "goida-airlines"
AS $$
DECLARE
    old_airplane_id integer;
    old_scheme_id integer;
    new_scheme_id integer;
BEGIN
    SELECT airplane_id INTO old_airplane_id
    FROM Flight WHERE id = p_flight_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Рейс % не найден', p_flight_id;
    END IF;

    tickets_to_reassign := 0;
    IF old_airplane_id = p_new_airplane_id THEN
        RETURN;
    END IF;

    UPDATE Flight SET airplane_id = p_new_airplane_id WHERE id = p_flight_id;

    SELECT scheme_id INTO old_scheme_id
    FROM Layout WHERE airplane_id = old_airplane_id;

    SELECT scheme_id INTO new_scheme_id
    FROM Layout WHERE airplane_id = p_new_airplane_id;

    IF old_scheme_id <> new_scheme_id THEN
        SELECT count(*) INTO tickets_to_reassign
        FROM Ticket t
        WHERE t.flight_id = p_flight_id AND t.status = 'действителен'
          AND NOT EXISTS (
              SELECT 1 FROM Seat s
              WHERE s.scheme_id = new_scheme_id AND s.seat_number = t.seat_number
          );
    END IF;
END;
$$;
