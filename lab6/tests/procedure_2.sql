

SET LOCAL search_path TO "goida-airlines";

CALL cancel_ticket(663);
SELECT * FROM Ticket t WHERE t.booking_id = 243;
---SELECT * FROM BOOKING b WHERE b.id = 243;

