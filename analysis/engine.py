
from datetime import date, timedelta
import pandas as pd
import requests

API_URL = "http://localhost:8000"


def main():
    readings = []

    start_day = date(2026, 11, 16)
    date_range = [start_day + timedelta(days=i) for i in range(9)]

    for day in date_range:
        response = requests.get(
            f"{API_URL}/readings",
            params={"day": day.isoformat()},
            timeout=30
        )
        

        response.raise_for_status()
        daily_readings = response.json()

        readings.extend(daily_readings)

        print(f"{day}: {len(daily_readings)} readings retrieved")

    df = pd.DataFrame(readings)

    print("\nDataset information:")
    print("Shape:", df.shape)
    print("Unique roads:", df["road_id"].nunique())
    print("Time range:", df["ts"].min(), "->", df["ts"].max())

    return df


if __name__ == "__main__":
    df = main()
