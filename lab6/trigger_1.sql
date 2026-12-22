SET search_path TO "goida-airlines";

CREATE OR REPLACE FUNCTION check_flight_airplane()
RETURNS trigger
LANGUAGE plpgsql
SET search_path TO "goida-airlines"
AS $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM Airplane
        WHERE id = NEW.airplane_id AND status <> 'исправно'
    ) THEN
        RAISE EXCEPTION 'Самолёт % не исправен для назначения на рейс', NEW.airplane_id;
    END IF;

    IF EXISTS (
        SELECT 1 FROM TechnicalWork
        WHERE airplane_id = NEW.airplane_id
          AND status IN ('запланирована', 'выполняется')
          AND NEW.flight_date BETWEEN planned_start AND planned_end
    ) THEN
        RAISE EXCEPTION 'Самолёт % недоступен из-за технических работ на дату %',
            NEW.airplane_id, NEW.flight_date;
    END IF;

    RETURN NEW;
END;
$$;

CREATE OR REPLACE TRIGGER check_flight_airplane
BEFORE INSERT OR UPDATE OF airplane_id, flight_date, planned_departure, planned_arrival
ON Flight
FOR EACH ROW
EXECUTE FUNCTION check_flight_airplane();
