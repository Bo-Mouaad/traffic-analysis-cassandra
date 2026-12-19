import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
from datetime import date, timedelta
import pandas as pd
from analysis import engine

st.set_page_config(page_title="Traffic Analysis Dashboard")

with st.sidebar:
    st.header("Filters")
    start_date = st.date_input("Start date", value=date(2026, 11, 16))
    days = st.number_input("Days", min_value=1, value=9)
    try:
        roads = engine.get_roads()
        road_options = ["All roads"] + [r["road_id"] for r in roads]
    except Exception as e:
        st.error(f"Failed to load road data: {e}")
        st.stop()
    road_choice = st.selectbox("Road", road_options)

if start_date is None or days is None or days < 1:
    st.error("Please select a valid start date and at least 1 day.")
    st.stop()

road_id = None if road_choice == "All roads" else road_choice

try:
    df = engine.fetch_readings(start_date, days, road_id)
except Exception as e:
    st.error(f"Failed to load data: {e}")
    st.stop()

if df is None or df.empty:
    st.info("No readings found for the selected range.")
    st.stop()

ds = engine.daily_summary(df)
ph = engine.peak_hours(df)
cc = engine.congestion_by_road(df, roads)
cp = engine.capacity_utilization_by_road(df, roads)

# Complete days only for cross-day comparisons (e.g., busiest day).
ds_complete = ds[ds["is_complete"]] if not ds.empty else ds.iloc[0:0]
busiest_day = ds_complete.loc[ds_complete["total_vehicles"].idxmax(), "day"] if not ds_complete.empty else None
avg_congestion = df["occupancy"].mean()

tab_overview, tab_evolution, tab_peaks, tab_congestion, tab_capacity, tab_incident = st.tabs(
    ["Overview", "Traffic Evolution", "Peak Hours", "Road Congestion", "Capacity Utilization", "Incident Detection"]
)

with tab_overview:
    col1, col2, col3 = st.columns(3)
    col1.metric("Total readings", len(df))
    col2.metric("Roads analyzed", df["road_id"].nunique())
    if pd.notna(avg_congestion):
        col3.metric("Avg occupancy", round(float(avg_congestion), 3))
    else:
        st.write("Avg occupancy: N/A")
    if busiest_day is not None:
        st.write(f"Busiest day: {busiest_day}")
    st.write(f"Selected range: {start_date} to {start_date + timedelta(days=days - 1)}")

with tab_evolution:
    st.subheader("Daily traffic volume")
    if not ds.empty:
        daily_chart = pd.DataFrame({"day": ds["day"], "total_vehicles": ds["total_vehicles"]})
        st.line_chart(daily_chart, x="day", y="total_vehicles")
    st.subheader("Hourly traffic evolution")
    hourly = ph["all"]
    if not hourly.empty:
        hourly_df = pd.DataFrame({"hour": hourly.index, "mean_vehicles": hourly.values})
        st.line_chart(hourly_df, x="hour", y="mean_vehicles")
    st.subheader("Daily summary")
    st.dataframe(ds)
    if not ds.empty and (~ds["is_complete"]).any():
        partial_days = ds.loc[~ds["is_complete"], "day"].astype(str).tolist()
        st.caption(f"Partial days (excluded from cross-day comparisons): {', '.join(partial_days)}")

with tab_peaks:
    wd = ph["weekday"].dropna()
    we = ph["weekend"].dropna()
    combined = pd.concat([wd.rename("Weekday"), we.rename("Weekend")], axis=1).dropna()
    if not combined.empty:
        combined = combined.reset_index()
        st.line_chart(combined, x="hour", y=["Weekday", "Weekend"])
    for label in ("all", "weekday", "weekend"):
        s = ph[label]
        top = s.sort_values(ascending=False).head(5)
        st.subheader(f"Peak hours ({label})")
        data = {"hour": top.index.tolist(), "mean_vehicles": top.values.tolist()}
        st.dataframe(pd.DataFrame(data))
        if not top.empty:
            best = top.idxmax()
            st.caption(f"Busiest hour: {best:02d}:00 with mean {top.max():.1f}")

with tab_congestion:
    if not cc.empty:
        cc_sorted = cc.sort_values("heavy_share", ascending=False)
        st.bar_chart(cc_sorted[["road_id", "heavy_share"]], x="road_id", y="heavy_share")
    cc_display = cc.copy()
    if not cc_display.empty:
        cc_display["heavy_share"] = cc_display["heavy_share"].map(lambda x: f"{x:.1%}")
        cc_display["mean_occupancy"] = cc_display["mean_occupancy"].map(lambda x: f"{x:.1%}")
    st.dataframe(cc_display)
    type_stats = cc.groupby("road_type")["heavy_share"].mean().reset_index() if not cc.empty else pd.DataFrame(columns=["road_type", "heavy_share"])
    if not type_stats.empty:
        st.bar_chart(type_stats, x="road_type", y="heavy_share")

with tab_capacity:
    if not cp.empty:
        st.bar_chart(cp[["road_id", "mean_utilization"]], x="road_id", y="mean_utilization")
    cp_display = cp.copy()
    if not cp_display.empty:
        cp_display["mean_utilization"] = cp_display["mean_utilization"].map(lambda x: f"{x:.1%}")
        cp_display["max_utilization"] = cp_display["max_utilization"].map(lambda x: f"{x:.1%}")
    st.dataframe(cp_display)

with tab_incident:
    st.header("Incident Detection")
    detected = engine.detect_anomalies(df)
    st.metric("Detected anomalies", len(detected))
    if not detected.empty:
        st.dataframe(detected[["road_id", "ts", "vehicle_count", "avg_speed", "occupancy", "congestion_level"]])
    if not detected.empty:
        counts = detected["road_id"].value_counts().sort_values(ascending=False).head(5)
        st.subheader("Roads with most detected anomalies")
        st.dataframe(counts.reset_index())
    metrics = engine.ground_truth_metrics(detected)
    if metrics is not None:
        st.subheader("Ground-truth evaluation")
        metrics_df = pd.DataFrame([{
            "Metric": ["True positives", "False positives", "False negatives", "Precision", "Recall", "F1-score"],
            "Value": [metrics["tp"], metrics["fp"], metrics["fn"], f"{metrics['precision']:.2f}", f"{metrics['recall']:.2f}", f"{metrics['f1']:.2f}"],
        }])
        st.dataframe(metrics_df)
    else:
        st.info("Ground-truth evaluation unavailable (data/readings.csv not found).")
    st.caption("Detected anomalies are based only on observable traffic readings; ground truth is used only for evaluation.")
