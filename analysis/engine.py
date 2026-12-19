from datetime import date, timedelta
import argparse
import pandas as pd
import requests

API_URL = "http://localhost:8000"


def get_roads():
    response = requests.get(f"{API_URL}/roads", timeout=10)
    response.raise_for_status()
    return response.json()


def collect_readings(start, days, road_id=None):
    daily = []
    for i in range(days):
        day = start + timedelta(days=i)
        if road_id is None:
            url = f"{API_URL}/readings"
        else:
            url = f"{API_URL}/roads/{road_id}/readings"
        response = requests.get(url, params={"day": day.isoformat()}, timeout=30)
        response.raise_for_status()
        daily.append(response.json())
    return daily


def fetch_readings(start, days, road_id=None, verbose=False):
    daily = collect_readings(start, days, road_id)
    if verbose:
        for i, day_readings in enumerate(daily):
            print(f"{start + timedelta(days=i)}: {len(day_readings)} readings retrieved")
    readings = [r for d in daily for r in d]
    if not readings:
        return pd.DataFrame()
    roads = get_roads()
    road_capacity = {r["road_id"]: r["capacity"] for r in roads}
    df = pd.DataFrame(readings)
    df["ts"] = pd.to_datetime(df["ts"])
    df["day"] = df["ts"].dt.date
    df["hour"] = df["ts"].dt.hour
    df["capacity_utilization"] = df["vehicle_count"] / df["road_id"].map(road_capacity)
    return df


def complete_days(df):
    counts = df.groupby("day").size()
    if counts.empty:
        return set()
    expected = counts.max()
    return set(counts[counts == expected].index)


def complete_df(df):
    days = complete_days(df)
    if not days:
        return df.iloc[0:0]
    return df[df["day"].isin(days)]


def daily_summary(df):
    if df.empty:
        return pd.DataFrame(columns=["day", "readings", "total_vehicles", "is_complete"])
    counts = df.groupby("day").size()
    expected = counts.max()
    rows = []
    for day in sorted(df["day"].unique()):
        n = int(counts.get(day, 0))
        total = int(df.loc[df["day"] == day, "vehicle_count"].sum())
        rows.append({"day": day, "readings": n, "total_vehicles": total, "is_complete": n == expected})
    return pd.DataFrame(rows)


def peak_hours(df):
    df_c = complete_df(df)

    def series(frame):
        return frame.groupby("hour")["vehicle_count"].mean()

    all_s = series(df_c)
    wd = df_c[df_c["ts"].dt.day_of_week < 5]
    we = df_c[df_c["ts"].dt.day_of_week >= 5]
    return {"all": all_s, "weekday": series(wd), "weekend": series(we)}


def congestion_by_road(df, roads):
    df_c = complete_df(df)
    info = {r["road_id"]: r for r in roads}
    rows = []
    for road_id, g in df_c.groupby("road_id"):
        heavy_share = (g["congestion_level"] == "heavy").mean()
        mean_occ = g["occupancy"].mean()
        r = info.get(road_id, {})
        rows.append({
            "road_id": road_id,
            "name": r.get("name", road_id),
            "road_type": r.get("road_type", ""),
            "heavy_share": heavy_share,
            "mean_occupancy": mean_occ,
        })
    out = pd.DataFrame(rows)
    if out.empty:
        out = pd.DataFrame(columns=["road_id", "name", "road_type", "heavy_share", "mean_occupancy"])
    out = out.sort_values(["heavy_share", "road_id"], ascending=[False, True]).reset_index(drop=True)
    return out


def capacity_utilization_by_road(df, roads):
    df_c = complete_df(df)
    info = {r["road_id"]: r for r in roads}
    rows = []
    for road_id, g in df_c.groupby("road_id"):
        util = g["capacity_utilization"]
        r = info.get(road_id, {})
        rows.append({
            "road_id": road_id,
            "name": r.get("name", road_id),
            "mean_utilization": util.mean(),
            "max_utilization": util.max(),
            "readings_over_0_9": int((util > 0.9).sum()),
        })
    out = pd.DataFrame(rows)
    if out.empty:
        out = pd.DataFrame(columns=["road_id", "name", "mean_utilization", "max_utilization", "readings_over_0_9"])
    return out


def detect_anomalies(df):
    """Return readings whose avg_speed is below half the road's median avg_speed."""
    if df is None or df.empty:
        return df.iloc[0:0]
    medians = df.groupby("road_id")["avg_speed"].median()
    threshold = df["road_id"].map(medians) * 0.5
    mask = df["avg_speed"] < threshold
    return df[mask].reset_index(drop=True)


def _norm_ts_value(ts):
    return pd.to_datetime(ts).strftime("%Y-%m-%d %H:%M:%S")


def ground_truth_metrics(detected_df):
    """Evaluate detected anomalies against data/readings.csv (ground truth)."""
    from pathlib import Path
    csv_path = Path(__file__).resolve().parent.parent / "data" / "readings.csv"
    if not csv_path.exists():
        return None
    gt = pd.read_csv(csv_path)
    gt_set = {(r.road_id, _norm_ts_value(r.ts)) for r in gt.itertuples() if r.incident}
    det_set = {(r.road_id, _norm_ts_value(r.ts)) for r in detected_df.itertuples()}
    tp = len(det_set & gt_set)
    fp = len(det_set - gt_set)
    fn = len(gt_set - det_set)
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "precision": precision, "recall": recall, "f1": f1, "total_incidents": len(gt_set)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", type=date.fromisoformat, default=date(2026, 11, 16))
    parser.add_argument("--days", type=int, default=9)
    parser.add_argument("--road-id", dest="road_id")
    args = parser.parse_args()

    df = fetch_readings(args.start, args.days, args.road_id, verbose=True)

    if df.empty:
        print("No readings retrieved")
        return None

    roads = get_roads()

    ds = daily_summary(df)
    print("\nDaily summary:")
    for _, row in ds.iterrows():
        flag = "" if row["is_complete"] else " (partial)"
        print(f"{row['day']}: readings={row['readings']}, total_vehicles={row['total_vehicles']}{flag}")

    print("\nDataset information:")
    print("Shape:", df.shape)
    print("Unique roads:", df["road_id"].nunique())
    print("Time range:", df["ts"].min(), "->", df["ts"].max())

    print("\nNote: results below are observations from this simulated dataset.")
    ph = peak_hours(df)
    for label in ("all", "weekday", "weekend"):
        s = ph[label]
        top = s.sort_values(ascending=False).head(5)
        print(f"\nPeak hours ({'all roads' if label == 'all' else label} (complete days)):")
        for h in top.index:
            print(f"  {h:02d}:00 -> mean vehicles per reading: {top[h]:.1f}")

    print("\nCongestion comparison by road (ranked by share of 'heavy' readings):")
    cc = congestion_by_road(df, roads)
    for _, row in cc.iterrows():
        print(f"  {row['road_id']} ({row['name']}, {row['road_type']}): heavy={row['heavy_share']:.2f}, mean_occupancy={row['mean_occupancy']:.3f}")

    print("\nRoad performance vs capacity (capacity_utilization = vehicle_count / capacity):")
    cp = capacity_utilization_by_road(df, roads)
    for _, row in cp.iterrows():
        print(f"  {row['road_id']} ({row['name']}): mean_utilization={row['mean_utilization']:.3f}, max={row['max_utilization']:.3f}, readings_over_0.9={row['readings_over_0_9']}")

    return df


if __name__ == "__main__":
    df = main()
