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
        road_options = ["All roads"] + [r["road_id"] for r in engine.get_roads()]
    except Exception:
        road_options = ["All roads"]
    road_choice = st.selectbox("Road", road_options)
    refresh = st.button("Refresh")

if refresh:
    st.rerun()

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

try:
    roads = engine.get_roads()
except Exception as e:
    st.error(f"Failed to load road data: {e}")
    st.stop()

ds = engine.daily_summary(df)
ph = engine.peak_hours(df)
cc = engine.congestion_by_road(df, roads)
cp = engine.capacity_utilization_by_road(df, roads)

# 1. Overview
st.header("Overview")
col1, col2 = st.columns(2)
total_readings = len(df)
num_roads = df["road_id"].nunique()
busiest_day = ds.loc[ds["total_vehicles"].idxmax(), "day"] if not ds.empty else None
avg_congestion = df["occupancy"].mean()
st.metric("Total readings", total_readings)
st.metric("Roads analyzed", num_roads)
if pd.notna(avg_congestion):
    st.metric("Avg occupancy", round(float(avg_congestion), 3))
else:
    st.write("Avg occupancy: N/A")
if busiest_day is not None:
    st.write(f"Busiest day: {busiest_day}")
st.write(f"Selected range: {start_date} to {start_date + timedelta(days=days - 1)}")

# 2. Traffic evolution
st.header("Traffic evolution")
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

# 3. Peak hours
st.header("Peak hours")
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

# 4. Road congestion
st.header("Road congestion")
if not cc.empty:
    cc_sorted = cc.sort_values("heavy_share", ascending=False)
    st.bar_chart(cc_sorted[["road_id", "heavy_share"]], x="road_id", y="heavy_share")
    st.dataframe(cc)
type_stats = cc.groupby("road_type")["heavy_share"].mean().reset_index() if not cc.empty else pd.DataFrame(columns=["road_type", "heavy_share"])
if not type_stats.empty:
    st.bar_chart(type_stats, x="road_type", y="heavy_share")

# 5. Capacity utilization
st.header("Capacity utilization")
if not cp.empty:
    st.bar_chart(cp[["road_id", "mean_utilization"]], x="road_id", y="mean_utilization")
    st.dataframe(cp)
