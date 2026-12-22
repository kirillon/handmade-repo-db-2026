SET search_path TO "goida-airlines";

CREATE OR REPLACE FUNCTION save_previous_airplane()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.previous_airplane_id := OLD.airplane_id;
    RETURN NEW;
END;
$$;

CREATE OR REPLACE TRIGGER save_previous_airplane
BEFORE UPDATE OF airplane_id ON Flight
FOR EACH ROW
WHEN (OLD.airplane_id <> NEW.airplane_id)
EXECUTE FUNCTION save_previous_airplane();
