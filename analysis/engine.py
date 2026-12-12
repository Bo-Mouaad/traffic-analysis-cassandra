
from datetime import date, timedelta
import argparse
import pandas as pd
import requests

API_URL = "http://localhost:8000"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", type=date.fromisoformat, default=date(2026, 11, 16))
    parser.add_argument("--days", type=int, default=9)
    parser.add_argument("--road-id", dest="road_id")
    args = parser.parse_args()

    readings = []
    date_range = [args.start + timedelta(days=i) for i in range(args.days)]

    for day in date_range:
        if args.road_id is None:
            url = f"{API_URL}/readings"
        else:
            url = f"{API_URL}/roads/{args.road_id}/readings"
        response = requests.get(
            url,
            params={"day": day.isoformat()},
            timeout=30
        )
        

        response.raise_for_status()
        daily_readings = response.json()

        readings.extend(daily_readings)

        print(f"{day}: {len(daily_readings)} readings retrieved")

    if not readings:
        print("No readings retrieved")
        return None

    roads_response = requests.get(f"{API_URL}/roads", timeout=10)
    roads_response.raise_for_status()
    roads = roads_response.json()
    road_capacity = {r["road_id"]: r["capacity"] for r in roads}

    df = pd.DataFrame(readings)
    df["ts"] = pd.to_datetime(df["ts"])
    df["day"] = df["ts"].dt.date
    df["hour"] = df["ts"].dt.hour

    # capacity_utilization = vehicle_count / capacity (readings are 30-minute intervals).
    # occupancy is the stored field and is kept separate.
    df["capacity_utilization"] = df["vehicle_count"] / df["road_id"].map(road_capacity)

    counts = df.groupby("day").size()
    expected = counts.max()
    complete_days = set(counts[counts == expected].index)

    print("\nDaily summary:")
    for day in sorted(df["day"].unique()):
        n = counts.get(day, 0)
        total = int(df.loc[df["day"] == day, "vehicle_count"].sum())
        flag = "" if day in complete_days else " (partial)"
        print(f"{day}: readings={n}, total_vehicles={total}{flag}")

    df_c = df[df["day"].isin(complete_days)]

    print("\nDataset information:")
    print("Shape:", df.shape)
    print("Unique roads:", df["road_id"].nunique())
    print("Time range:", df["ts"].min(), "->", df["ts"].max())

    def print_peak(frame, label):
        by_hour = frame.groupby("hour")["vehicle_count"].mean()
        top = by_hour.sort_values(ascending=False).head(5)
        print(f"\nPeak hours ({label}):")
        for h in top.index:
            print(f"  {h:02d}:00 -> mean vehicles per reading: {top[h]:.1f}")

    print("\nNote: results below are observations from this simulated dataset.")
    print_peak(df_c, "all roads (complete days)")
    wd = df_c[df_c["ts"].dt.day_of_week < 5]
    we = df_c[df_c["ts"].dt.day_of_week >= 5]
    print_peak(wd, "weekday (complete days)")
    print_peak(we, "weekend (complete days)")

    road_info = {r["road_id"]: r for r in roads}
    print("\nCongestion comparison by road (ranked by share of 'heavy' readings):")
    stats = []
    for road_id, g in df_c.groupby("road_id"):
        heavy_share = (g["congestion_level"] == "heavy").mean()
        mean_occ = g["occupancy"].mean()
        info = road_info.get(road_id, {})
        stats.append((heavy_share, road_id, info.get("name", road_id), info.get("road_type", ""), mean_occ))
    stats.sort(key=lambda x: x[0], reverse=True)
    for heavy_share, road_id, name, rtype, mean_occ in stats:
        print(f"  {road_id} ({name}, {rtype}): heavy={heavy_share:.2f}, mean_occupancy={mean_occ:.3f}")

    print("\nRoad performance vs capacity (capacity_utilization = vehicle_count / capacity):")
    for road_id, g in df_c.groupby("road_id"):
        util = g["capacity_utilization"]
        info = road_info.get(road_id, {})
        over = int((util > 0.9).sum())
        print(f"  {road_id} ({info.get('name', road_id)}): mean_utilization={util.mean():.3f}, max={util.max():.3f}, readings_over_0.9={over}")

    return df


if __name__ == "__main__":
    df = main()
