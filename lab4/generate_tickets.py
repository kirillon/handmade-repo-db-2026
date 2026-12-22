"""Массовая продажа билетов на плановые рейсы без продаж."""
import argparse
import os

import psycopg
from dotenv import load_dotenv
from psycopg import sql


def fill_tickets(conn, schema, target):
    conn.execute(sql.SQL('SET LOCAL search_path TO {}').format(sql.Identifier(schema)))
    conn.execute('LOCK TABLE Ticket, Booking IN SHARE ROW EXCLUSIVE MODE')
    current, last_number = conn.execute('SELECT count(*), coalesce(max(number), 0) FROM Ticket').fetchone()
    needed = target - current
    if needed <= 0:
        return current

    # Одна строка на рейс. Распределяем продажи пропорционально числу кресел.
    conn.execute("""
        CREATE TEMP TABLE sale_flights ON COMMIT DROP AS
        WITH cabins AS (
            SELECT scheme_id, array_agg(seat_number ORDER BY seat_number) AS seats
            FROM Seat GROUP BY scheme_id
        ), flights AS (
            SELECT f.id, f.flight_date, l.scheme_id, c.seats, cardinality(c.seats) AS capacity
            FROM Flight f JOIN Layout l ON l.airplane_id = f.airplane_id
            JOIN cabins c ON c.scheme_id = l.scheme_id
            WHERE f.status = 'запланирован' AND f.planned_departure > current_timestamp
              AND NOT EXISTS (SELECT FROM Ticket t WHERE t.flight_id = f.id)
        )
        SELECT *, row_number() OVER w AS pos, sum(capacity) OVER w AS seat_end
        FROM flights WINDOW w AS (ORDER BY flight_date, id)
    """)
    flights, capacity = conn.execute('SELECT count(*), max(seat_end) FROM sale_flights').fetchone()
    if needed > (capacity or 0):
        raise ValueError(f'Требуется {needed:,} мест, на плановых рейсах без продаж есть {capacity or 0:,}.')
    conn.execute('CREATE UNIQUE INDEX ON sale_flights (id)')
    conn.execute('CREATE UNIQUE INDEX ON sale_flights (pos)')
    conn.execute("""
        CREATE TEMP TABLE buyers ON COMMIT DROP AS
        SELECT (row_number() OVER (ORDER BY id) - 1)::int AS slot, id, full_name
        FROM Passenger
    """)
    buyers = conn.execute('SELECT count(*) FROM buyers').fetchone()[0]
    max_load = conn.execute(
        'SELECT max(seat_end * %s / %s - (seat_end - capacity) * %s / %s) FROM sale_flights',
        (needed, capacity, needed, capacity),
    ).fetchone()[0]
    if buyers < max_load:
        raise ValueError('Недостаточно разных пассажиров для одного рейса.')

    # На каждые 10 000 рейсов — серия именных броней. В билете и в брони
    # указан один и тот же пассажир. INSERT выполняется ограниченными порциями.
    conn.execute('CREATE TEMP TABLE sale_buyers (slot int PRIMARY KEY, passenger int, booking int) ON COMMIT DROP')
    code = conn.execute('SELECT coalesce(max(code), 0) FROM Booking').fetchone()[0]
    for first in range(1, flights + 1, 10000):
        last = min(first + 9999, flights)
        start_no, end_no, valid_to = conn.execute("""
            SELECT min((seat_end - capacity) * %s / %s), max(seat_end * %s / %s), max(flight_date)
            FROM sale_flights WHERE pos BETWEEN %s AND %s
        """, (needed, capacity, needed, capacity, first, last)).fetchone()
        n_buyers = min(buyers, end_no - start_no)
        if not n_buyers:
            continue
        conn.execute('TRUNCATE pg_temp.sale_buyers')
        conn.execute("""
            WITH booked AS (
                INSERT INTO Booking (code, customer_name, created_at, valid_to, status)
                SELECT %s + slot + 1, left(full_name, 70), current_date, %s, 'оплачено'
                FROM buyers WHERE slot < %s RETURNING id, code
            )
            INSERT INTO sale_buyers
            SELECT b.slot, b.id, r.id FROM buyers b JOIN booked r ON r.code = %s + b.slot + 1
        """, (code, valid_to, n_buyers, code))
        code += n_buyers
        conn.execute('INSERT INTO BookingPassengerList (booking_id, p_id) SELECT booking, passenger FROM sale_buyers')
        conn.execute('ANALYZE sale_buyers')
        for lo in range(first, last + 1, 1000):
            conn.execute("""
                INSERT INTO Ticket (number, booking_id, passenger_id, flight_id, scheme_id,
                                    seat_number, fare, cost, currency, max_baggage_weight, status)
                SELECT %s + t.n, b.booking, b.passenger, f.id, f.scheme_id,
                       f.seats[1 + ((t.n - 1) %% f.capacity)::int], 'стандартный',
                       4000 + f.id %% 2000, 'рубль', 23, 'действителен'
                FROM sale_flights f
                CROSS JOIN LATERAL generate_series((f.seat_end - f.capacity) * %s / %s + 1,
                                                    f.seat_end * %s / %s) AS t(n)
                JOIN sale_buyers b ON b.slot = (t.n - 1 - %s) %% %s
                WHERE f.pos BETWEEN %s AND %s
            """, (last_number, needed, capacity, needed, capacity, start_no, n_buyers, lo, min(lo + 999, last)))
        print(f'Подготовлено билетов: {current + end_no:,} / {target:,}', flush=True)
    return target


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target', type=int, default=40_000_000)
    parser.add_argument('--schema', default='goida-airlines')
    args = parser.parse_args()
    load_dotenv()
    with psycopg.connect(host='127.0.0.1', dbname=os.environ['POSTGRES_DB'],
                         user=os.environ['POSTGRES_USER'], password=os.environ['POSTGRES_PASSWORD']) as conn:
        total = fill_tickets(conn, args.schema, args.target)
    print(f'Билетов в базе: {total:,}')
