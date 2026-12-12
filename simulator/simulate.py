"""
Traffic simulator. Roads are read from the API (GET /roads), readings are generated
for each road, saved to data/readings.csv, and optionally POSTed to the API.

Run from the project root, with the API running:
    python simulator/simulate.py            # generate + save CSV only
    python simulator/simulate.py --send     # also POST every reading
    python simulator/simulate.py --send --limit 50   # test with 50 readings first
"""
import argparse
import math
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import requests

SEED = 7
READINGS_PER_ROAD = 400
STEP_MINUTES = 30
START = datetime(2026, 11, 16, 0, 0, tzinfo=timezone.utc)   # a Monday, UTC
API_URL = "http://localhost:8000"
N_INCIDENTS = 7
DATA_DIR = Path("data")


# ---------- Traffic model ----------
def hour_factor(hour: float) -> float:
    """Multiplier by hour of day: morning peak ~08:00, evening peak ~18:00, quiet at night."""
    morning = math.exp(-((hour - 8.0) ** 2) / (2 * 1.2 ** 2))
    evening = math.exp(-((hour - 18.0) ** 2) / (2 * 1.5 ** 2))
    return 0.15 + 0.85 * max(morning, evening)


def day_factor(weekday: int) -> float:
    """Monday=0 ... Sunday=6. Weekends have less traffic."""
    return 0.6 if weekday >= 5 else 1.0


def congestion_level(speed: float, free_flow: float) -> str:
    ratio = speed / free_flow
    if ratio > 0.75:
        return "free"
    if ratio > 0.5:
        return "moderate"
    return "heavy"


def base_share(road_id: str) -> float:
    """Hidden simulator parameter: how busy a road is, stable per road_id and SEED."""
    return 0.6 + 0.4 * random.Random(f"{SEED}-{road_id}").random()


# ---------- Roads ----------
def load_roads() -> pd.DataFrame:
    """Read the roads from the API (which reads them from Cassandra)."""
    resp = requests.get(f"{API_URL}/roads", timeout=10)
    resp.raise_for_status()
    roads = pd.DataFrame(resp.json()).sort_values("road_id").reset_index(drop=True)
    if roads.empty:
        raise SystemExit("No roads returned by the API. Seed the roads table first.")
    roads["base_share"] = roads["road_id"].map(base_share)
    return roads


# ---------- Generation ----------
def pick_incidents(rng: np.random.Generator, road_ids: list[str]) -> set[tuple[str, int]]:
    """Return a set of (road_id, time_index) readings affected by an incident."""
    affected = set()
    for _ in range(N_INCIDENTS):
        road_id = road_ids[int(rng.integers(0, len(road_ids)))]
        start = int(rng.integers(0, READINGS_PER_ROAD - 4))
        for i in range(start, start + int(rng.integers(2, 5))):
            affected.add((road_id, i))
    return affected


def generate(roads: pd.DataFrame) -> pd.DataFrame:
    rng = np.random.default_rng(SEED)
    incidents = pick_incidents(rng, roads["road_id"].tolist())

    rows = []
    for road in roads.itertuples():
        for i in range(READINGS_PER_ROAD):
            ts = START + timedelta(minutes=STEP_MINUTES * i)
            hour = ts.hour + ts.minute / 60

            load = road.base_share * hour_factor(hour) * day_factor(ts.weekday())
            volume = road.capacity * load * rng.normal(1.0, 0.08)
            is_incident = (road.road_id, i) in incidents
            if is_incident:
                volume *= 0.5                      # fewer cars get through

            volume = float(np.clip(volume, 0, road.capacity))
            occupancy = volume / road.capacity
            speed = road.free_flow * (1 - 0.75 * occupancy ** 2) + rng.normal(0, 2)
            if is_incident:
                speed *= 0.3                       # sudden slowdown
            speed = max(speed, 5.0)

            rows.append({
                "road_id": road.road_id,
                "ts": ts,
                "vehicle_count": int(round(volume)),
                "avg_speed": round(speed, 1),
                "occupancy": round(occupancy, 3),
                "congestion_level": congestion_level(speed, road.free_flow),
                "incident": is_incident,           # ground truth for checking, NOT sent to the API
            })

    return pd.DataFrame(rows).sort_values(["ts", "road_id"]).reset_index(drop=True)


# ---------- Output ----------
def summarize(readings: pd.DataFrame) -> None:
    print(f"\nReadings: {len(readings)}  |  roads: {readings.road_id.nunique()}")
    print(f"From {readings.ts.min()} to {readings.ts.max()}")
    print("\nCongestion levels:")
    print(readings.congestion_level.value_counts().to_string())
    by_hour = readings.groupby(readings.ts.dt.hour).vehicle_count.mean().round(0)
    print("\nBusiest hours (mean vehicles per reading):")
    print(by_hour.sort_values(ascending=False).head(5).to_string())
    weekend = readings.ts.dt.weekday >= 5
    print(f"\nMean vehicles, weekday: {readings[~weekend].vehicle_count.mean():.0f} "
          f"| weekend: {readings[weekend].vehicle_count.mean():.0f}")
    print(f"Planted incident readings: {int(readings.incident.sum())}")


def send(readings: pd.DataFrame) -> None:
    session = requests.Session()
    payload_cols = ["road_id", "ts", "vehicle_count", "avg_speed", "occupancy", "congestion_level"]
    failures = 0
    for n, row in enumerate(readings[payload_cols].itertuples(index=False), start=1):
        payload = row._asdict()
        payload["ts"] = payload["ts"].isoformat()
        resp = session.post(f"{API_URL}/readings", json=payload, timeout=10)
        if resp.status_code >= 300:
            failures += 1
            print(f"Reading {n} failed: {resp.status_code} {resp.text[:100]}")
        if n % 1000 == 0:
            print(f"Sent {n}/{len(readings)}")
    print(f"Done. Sent {len(readings)}, failures: {failures}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--send", action="store_true", help="POST readings to the API")
    parser.add_argument("--limit", type=int, help="only send the first N readings (for testing)")
    args = parser.parse_args()

    roads = load_roads()
    readings = generate(roads)

    DATA_DIR.mkdir(exist_ok=True)
    readings.to_csv(DATA_DIR / "readings.csv", index=False)   # keeps the planted incident flags
    summarize(readings)

    if args.send:
        send(readings.head(args.limit) if args.limit else readings)


if __name__ == "__main__":
    main()