
from datetime import timezone
from cassandra.query import BatchStatement, BatchType
from app.db import session


def get_all_roads():
    rows = session.execute("""
        SELECT road_id, name, road_type, capacity, free_flow
        FROM roads
    """)

    return [
        {
            "road_id": r.road_id,
            "name": r.name,
            "road_type": r.road_type,
            "capacity": r.capacity,
            "free_flow": r.free_flow
        }
        for r in rows
    ]


INSERT_BY_ROAD_DAY = session.prepare("""
    INSERT INTO readings_by_road_day
    (road_id, day, ts, vehicle_count, avg_speed, occupancy, congestion_level)
    VALUES (?, ?, ?, ?, ?, ?, ?)
""")


INSERT_BY_DAY = session.prepare("""
    INSERT INTO readings_by_day
    (day, ts, road_id, vehicle_count, avg_speed, occupancy, congestion_level)
    VALUES (?, ?, ?, ?, ?, ?, ?)
""")


def insert_reading(r):
    ts = r.ts

    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)

    ts = ts.astimezone(timezone.utc)
    day = ts.date()

    batch = BatchStatement(batch_type=BatchType.LOGGED)

    batch.add(
        INSERT_BY_ROAD_DAY,
        (r.road_id, day, ts, r.vehicle_count,
         r.avg_speed, r.occupancy, r.congestion_level)
    )

    batch.add(
        INSERT_BY_DAY,
        (day, ts, r.road_id, r.vehicle_count,
         r.avg_speed, r.occupancy, r.congestion_level)
    )

    session.execute(batch)


def _reading_dict(r):
    return {
        "day": str(r.day),
        "ts": r.ts.isoformat(),
        "road_id": r.road_id,
        "vehicle_count": r.vehicle_count,
        "avg_speed": r.avg_speed,
        "occupancy": r.occupancy,
        "congestion_level": r.congestion_level
    }


def get_readings_by_day(day):
    rows = session.execute("""
        SELECT day, ts, road_id, vehicle_count,
               avg_speed, occupancy, congestion_level
        FROM readings_by_day
        WHERE day = %s
    """, (day,))

    return [_reading_dict(r) for r in rows]


def get_readings_by_road_day(road_id, day):
    rows = session.execute("""
        SELECT day, ts, road_id, vehicle_count,
               avg_speed, occupancy, congestion_level
        FROM readings_by_road_day
        WHERE road_id = %s AND day = %s
    """, (road_id, day))

    return [_reading_dict(r) for r in rows]
