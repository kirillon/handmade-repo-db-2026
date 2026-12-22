SET search_path TO "goida-airlines";

CREATE OR REPLACE PROCEDURE cancel_ticket(IN p_ticket_id integer)
LANGUAGE plpgsql
SET search_path TO "goida-airlines"
AS $$
DECLARE
    ticket_booking_id integer;
    current_ticket_status ticket_status;
    current_flight_status flight_status;
    departure timestamp;
BEGIN
    SELECT b.id INTO ticket_booking_id
    FROM Booking b JOIN Ticket t ON t.booking_id = b.id
    WHERE t.id = p_ticket_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Билет % не найден', p_ticket_id;
    END IF;

    SELECT t.status, f.status, f.actual_departure
    INTO current_ticket_status, current_flight_status, departure
    FROM Ticket t JOIN Flight f ON f.id = t.flight_id
    WHERE t.id = p_ticket_id;

    IF current_ticket_status = 'отменен' THEN
        RAISE EXCEPTION 'Билет % уже отменён', p_ticket_id;
    END IF;

    IF departure IS NOT NULL OR current_flight_status IN ('вылетел', 'в воздухе', 'прибыл') THEN
        RAISE EXCEPTION 'Нельзя отменить билет %: рейс уже начался', p_ticket_id;
    END IF;

    UPDATE Ticket SET status = 'отменен' WHERE id = p_ticket_id;

    IF NOT EXISTS (
        SELECT 1 FROM Ticket
        WHERE booking_id = ticket_booking_id AND status <> 'отменен'
    ) THEN
        UPDATE Booking SET status = 'отмена' WHERE id = ticket_booking_id;
    END IF;
END;
$$;
