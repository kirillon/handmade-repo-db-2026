import os
from pathlib import Path

import psycopg
import pytest
from dotenv import load_dotenv


LAB6 = Path(__file__).resolve().parent


def setup_data(conn):
    conn.execute("""
        INSERT INTO Airport VALUES
            (-601, 'QZX', 'Лаб6: вылет', 'А', 'Россия'),
            (-602, 'QZY', 'Лаб6: прилёт', 'Б', 'Россия')
    """)
    conn.execute("""
        INSERT INTO AirplaneType VALUES
            (-601, 'Лаб6: тип А', 'Тест', 3, 800, 10, 4000, 50000, 30),
            (-602, 'Лаб6: тип Б', 'Тест', 1, 800, 10, 4000, 50000, 30)
    """)
    conn.execute("""
        INSERT INTO Airplane VALUES
            (-601, -601, 'LAB6001', '2026-01-01', 'исправно'),
            (-602, -602, 'LAB6002', '2026-01-01', 'исправно'),
            (-603, -601, 'LAB6003', '2026-01-01', 'на тех обслуживании'),
            (-604, -602, 'LAB6004', '2026-01-01', 'исправно')
    """)
    conn.execute("""
        INSERT INTO CabinScheme VALUES
            (-601, -601, 1, '2026-01-01', 'принята'),
            (-602, -602, 1, '2026-01-01', 'принята')
    """)
    conn.execute("""
        INSERT INTO Layout (id, airplane_id, scheme_id) VALUES
            (-601, -601, -601), (-602, -602, -602), (-604, -604, -602)
    """)
    conn.execute("""
        INSERT INTO Seat VALUES
            (-601, '1A', 'эконом', false), (-601, '1B', 'эконом', false),
            (-601, '1C', 'эконом', false), (-602, '1A', 'эконом', false)
    """)
    conn.execute("""
        INSERT INTO Schedule VALUES
            (-601, -601, -602, '2099-01-01', '2099-12-31', '{понедельник}',
             '10:00', '12:00', 0, 'принята')
    """)
    conn.execute("""
        -- Допустимая пакетная вставка.
        INSERT INTO Flight (id, schedule_id, departure_airport_id, arrival_airport_id,
                            airplane_id, flight_number, flight_date, planned_departure,
                            planned_arrival, status)
        VALUES
            (-601, -601, -601, -602, -601, 2100000601, '2099-01-01', '2099-01-01 10:00', '2099-01-01 12:00', 'запланирован'),
            (-602, -601, -601, -602, -601, 2100000602, '2099-01-02', '2099-01-02 10:00', '2099-01-02 12:00', 'запланирован')
    """)
    conn.execute("""
        INSERT INTO Incident VALUES
            (-601, -601, -601, '2099-01-01', 'техническая неисправность', 'Тест', 1, 'Тест', 'закрыт', 0)
    """)
    conn.execute("""
        INSERT INTO TechnicalWork VALUES
            (-601, -602, -601, 'осмотр', '2099-01-03', '2099-01-04', '2099-01-03', '2099-01-04', 'Тест', 'запланирована')
    """)
    conn.execute("""
        INSERT INTO Booking VALUES
            (-601, 2100000601, 'Тест', '2099-01-01', '2099-01-05', 'оплачено'),
            (-602, 2100000602, 'Тест', '2099-01-01', '2099-01-05', 'оплачено')
    """)
    conn.execute("""
        INSERT INTO Passenger VALUES
            (-601, 'Тест', 'паспорт', 'ЛАБ6', '000000', '2000-01-01', 'другое', 'Россия')
    """)
    conn.execute("""
        INSERT INTO Ticket VALUES
            (-601, 2100000601, -601, -601, -601, -601, '1A', NULL, 'стандартный', 100, 'рубль', 0, 'действителен'),
            (-602, 2100000602, -601, -601, -601, -601, '1B', NULL, 'стандартный', 100, 'рубль', 0, 'действителен'),
            (-603, 2100000603, -601, -601, -601, -601, '1C', NULL, 'стандартный', 100, 'рубль', 0, 'действителен'),
            (-604, 2100000604, -602, -601, -602, -601, '1A', NULL, 'стандартный', 100, 'рубль', 0, 'действителен')
    """)



@pytest.fixture
def db():
    load_dotenv(LAB6.parent / "lab4" / ".env")
    dsn = os.getenv("LAB6_TEST_DSN")
    if dsn:
        conn = psycopg.connect(dsn)
    else:
        conn = psycopg.connect(
            host="127.0.0.1",
            dbname=os.getenv("POSTGRES_DB"),
            user=os.getenv("POSTGRES_USER"),
            password=os.getenv("POSTGRES_PASSWORD"),
        )

    with conn:
        try:
            conn.execute('SET LOCAL search_path TO "goida-airlines"')
            setup_data(conn)
            yield conn
        finally:
            conn.rollback()


def test_trigger_1_insert_positive(db):
    db.execute("""
        INSERT INTO Flight (id, schedule_id, departure_airport_id, arrival_airport_id,
                            airplane_id, flight_number, flight_date, planned_departure,
                            planned_arrival, status)
        VALUES
            (-603, -601, -601, -602, -601, 2100000603, '2099-01-03',
             '2099-01-03 10:00', '2099-01-03 12:00', 'запланирован'),
            (-604, -601, -601, -602, -602, 2100000604, '2099-01-05',
             '2099-01-05 10:00', '2099-01-05 12:00', 'запланирован')
    """)
    assert db.execute("""
        SELECT id, airplane_id FROM Flight WHERE id IN (-603, -604) ORDER BY id
    """).fetchall() == [(-604, -602), (-603, -601)]


@pytest.mark.parametrize(
    ("airplane_id", "message"),
    [(-603, "не исправен"), (-602, "технических работ")],
    ids=["airplane_status", "technical_work"],
)
def test_trigger_1_insert_negative(db, airplane_id, message):
    with pytest.raises(psycopg.errors.RaiseException, match=message), db.transaction():
        db.execute("""
            INSERT INTO Flight (id, schedule_id, departure_airport_id, arrival_airport_id,
                                airplane_id, flight_number, flight_date, planned_departure,
                                planned_arrival, status)
            VALUES
                (-603, -601, -601, -602, -601, 2100000603, '2099-01-03',
                 '2099-01-03 10:00', '2099-01-03 12:00', 'запланирован'),
                (-604, -601, -601, -602, %s, 2100000604, '2099-01-03',
                 '2099-01-03 10:00', '2099-01-03 12:00', 'запланирован')
        """, (airplane_id,))

    assert db.execute("SELECT id FROM Flight WHERE id IN (-603, -604)").fetchall() == []


def test_trigger_1_update_positive(db):
    db.execute("""
        UPDATE Flight
        SET airplane_id = -602, flight_date = '2099-01-05',
            planned_departure = '2099-01-05 11:00', planned_arrival = '2099-01-05 13:00'
        WHERE id = -601
    """)
    assert db.execute("""
        SELECT airplane_id, flight_date::text, planned_departure::time::text
        FROM Flight WHERE id = -601
    """).fetchone() == (-602, "2099-01-05", "11:00:00")


@pytest.mark.parametrize("flight_date", ["2099-01-03", "2099-01-04"], ids=["first_day", "last_day"])
def test_trigger_1_update_negative_1(db, flight_date):
    db.execute("UPDATE Flight SET airplane_id = -602 WHERE id = -601")
    with pytest.raises(psycopg.errors.RaiseException, match="технических работ"), db.transaction():
        db.execute("UPDATE Flight SET flight_date = %s WHERE id = -601", (flight_date,))

    assert db.execute("SELECT flight_date::text FROM Flight WHERE id = -601").fetchone() == (
        "2099-01-01",
    )


def test_trigger_1_update_negative_2(db):
    db.execute("UPDATE Airplane SET status = 'на тех обслуживании' WHERE id = -601")
    with pytest.raises(psycopg.errors.RaiseException, match="не исправен"), db.transaction():
        db.execute("UPDATE Flight SET planned_departure = '2099-01-01 11:00' WHERE id = -601")

    assert db.execute("""
        SELECT planned_departure::time::text FROM Flight WHERE id = -601
    """).fetchone() == ("10:00:00",)


def test_trigger_2_update_positive(db):
    db.execute("UPDATE Flight SET airplane_id = -602 WHERE id IN (-601, -602)")
    assert db.execute("""
        SELECT airplane_id, previous_airplane_id FROM Flight WHERE id IN (-601, -602)
    """).fetchall() == [(-602, -601), (-602, -601)]

    db.execute("UPDATE Flight SET airplane_id = -604 WHERE id = -601")
    assert db.execute("""
        SELECT airplane_id, previous_airplane_id FROM Flight WHERE id = -601
    """).fetchone() == (-604, -602)


def test_trigger_2_update_negative(db):
    db.execute("UPDATE Flight SET airplane_id = -602 WHERE id = -601")
    db.execute("UPDATE Flight SET airplane_id = -602 WHERE id = -601")
    assert db.execute("""
        SELECT airplane_id, previous_airplane_id FROM Flight WHERE id = -601
    """).fetchone() == (-602, -601)


def test_procedure_1_positive_1(db):
    assert db.execute("CALL replace_flight_airplane(-601, -602, NULL)").fetchone() == (2,)
    assert db.execute("""
        SELECT airplane_id, previous_airplane_id FROM Flight WHERE id = -601
    """).fetchone() == (-602, -601)
    assert db.execute("""
        SELECT scheme_id, seat_number FROM Ticket WHERE flight_id = -601 ORDER BY seat_number
    """).fetchall() == [(-601, "1A"), (-601, "1B"), (-601, "1C")]


def test_procedure_1_positive_2(db):
    db.execute("CALL replace_flight_airplane(-601, -602, NULL)")
    assert db.execute("CALL replace_flight_airplane(-601, -604, NULL)").fetchone() == (0,)
    assert db.execute("""
        SELECT airplane_id, previous_airplane_id FROM Flight WHERE id = -601
    """).fetchone() == (-604, -602)


def test_procedure_1_negative(db):
    with pytest.raises(psycopg.errors.RaiseException, match="не исправен"), db.transaction():
        db.execute("CALL replace_flight_airplane(-601, -603, NULL)")

    assert db.execute("""
        SELECT airplane_id, previous_airplane_id FROM Flight WHERE id = -601
    """).fetchone() == (-601, None)


def test_procedure_2_positive_1(db):
    db.execute("CALL cancel_ticket(-601)")
    assert db.execute("SELECT status FROM Ticket WHERE id = -601").fetchone() == ("отменен",)
    assert db.execute("SELECT status FROM Booking WHERE id = -601").fetchone() == ("оплачено",)


def test_procedure_2_positive_2(db):
    db.execute("CALL cancel_ticket(-601)")
    db.execute("CALL cancel_ticket(-602)")
    assert db.execute("SELECT status FROM Booking WHERE id = -601").fetchone() == ("оплачено",)

    db.execute("CALL cancel_ticket(-603)")
    assert db.execute("""
        SELECT count(*) FROM Ticket WHERE booking_id = -601 AND status = 'отменен'
    """).fetchone() == (3,)
    assert db.execute("SELECT status FROM Booking WHERE id = -601").fetchone() == ("отмена",)


# Повторная отмена билета отклоняется
def test_procedure_2_negative_1(db):
    db.execute("CALL cancel_ticket(-601)")
    with pytest.raises(psycopg.errors.RaiseException, match="уже отменён"), db.transaction():
        db.execute("CALL cancel_ticket(-601)")

    assert db.execute("SELECT status FROM Ticket WHERE id = -601").fetchone() == ("отменен",)
    assert db.execute("SELECT status FROM Booking WHERE id = -601").fetchone() == ("оплачено",)


# Билет начатого рейса отменить нельзя
def test_procedure_2_negative_2(db):
    db.execute("UPDATE Flight SET status = 'в воздухе' WHERE id = -602")
    with pytest.raises(psycopg.errors.RaiseException, match="рейс уже начался"), db.transaction():
        db.execute("CALL cancel_ticket(-604)")

    assert db.execute("SELECT status FROM Ticket WHERE id = -604").fetchone() == ("действителен",)
    assert db.execute("SELECT status FROM Booking WHERE id = -602").fetchone() == ("оплачено",)
