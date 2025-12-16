import os
from datetime import datetime, timedelta
import pandas as pd
import streamlit as st
import altair as alt

# Local dev: load .env if present (HF Spaces uses Secrets, so this is harmless there)
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
except Exception:
    pass

from dynamo import query_items

st.set_page_config(page_title="Climate Dashboard", layout="wide")

LOCATION_ID = os.getenv("LOCATION_ID", "ARG_PARANA")

st.title("🌤️ Climate Dashboard")
st.caption(f"Location: {LOCATION_ID}")


@st.cache_data(ttl=600)
def load_daily_last_30(location_id: str) -> pd.DataFrame:
    items = query_items(location_id, "DAY#")
    df = pd.DataFrame(items)

    if df.empty:
        return df

    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna(subset=["date"])
    df = df.sort_values("date")
    cutoff = datetime.utcnow().date() - timedelta(days=30)
    df = df[df["date"].dt.date >= cutoff]

    for c in ["tmin", "tmax", "tmean"]:
        if c in df.columns:
            df[c] = df[c].astype(float)

    return df


@st.cache_data(ttl=600)
def load_month_last_12(location_id: str) -> pd.DataFrame:
    items = query_items(location_id, "MONTH#")
    df = pd.DataFrame(items)

    if df.empty:
        return df

    df["month"] = pd.to_datetime(df["month"] + "-01", errors="coerce")
    df = df.dropna(subset=["month"]).sort_values("month")

    if "tmean_month" in df.columns:
        df["tmean_month"] = df["tmean_month"].astype(float)

    return df.tail(12)


@st.cache_data(ttl=600)
def load_hourly_last_24(location_id: str) -> pd.DataFrame:
    items = query_items(location_id, "HOUR#")
    df = pd.DataFrame(items)

    if df.empty:
        return df

    df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce", utc=True)
    df = df.dropna(subset=["timestamp"])
    df["timestamp"] = df["timestamp"].dt.tz_localize(None)
    cutoff = datetime.utcnow() - timedelta(hours=24)
    df = df[df["timestamp"] >= cutoff]
    df = df.sort_values("timestamp")

    if "temperature" in df.columns:
        df["temperature"] = df["temperature"].astype(float)

    return df


@st.cache_data(ttl=600)
def load_daily_history(location_id: str, months: int = 12) -> pd.DataFrame:
    items = query_items(location_id, "DAY#")
    df = pd.DataFrame(items)

    if df.empty:
        return df

    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna(subset=["date"]).sort_values("date")
    cutoff = datetime.utcnow().date() - timedelta(days=months * 31)
    df = df[df["date"].dt.date >= cutoff]

    for c in ["tmin", "tmax", "tmean"]:
        if c in df.columns:
            df[c] = df[c].astype(float)

    return df


col1, col2 = st.columns(2)

with col1:
    st.subheader("Monthly mean temperature (last 12 months)")
    dfm = load_month_last_12(LOCATION_ID)
    if dfm.empty:
        st.info("No monthly data yet.")
    else:
        min_mean = dfm["tmean_month"].min()
        max_mean = dfm["tmean_month"].max()
        if pd.isna(min_mean) or pd.isna(max_mean) or min_mean == max_mean:
            color_scale = alt.Scale(scheme="redblue")
        else:
            color_scale = alt.Scale(scheme="redblue", domain=[max_mean, min_mean])

        chart = (
            alt.Chart(dfm)
            .mark_bar(size=40)
            .encode(
                x=alt.X("month:T", title="Month"),
                y=alt.Y("tmean_month:Q", title="Mean temperature (°C)"),
                color=alt.Color("tmean_month:Q", scale=color_scale, legend=None),
                tooltip=[
                    alt.Tooltip("month:T", title="Month"),
                    alt.Tooltip("tmean_month:Q", title="Mean °C", format=".1f"),
                ],
            )
            .properties(height=300)
        )
        st.altair_chart(chart, use_container_width=True)
        st.dataframe(dfm[["month", "tmean_month"]], use_container_width=True)

with col2:
    st.subheader("Daily temperatures (last 30 days)")
    dfd = load_daily_last_30(LOCATION_ID)
    if dfd.empty:
        st.info("No daily data yet. Run the Airflow DAG to populate DynamoDB.")
    else:
        df_long = dfd.melt(id_vars=["date"], value_vars=["tmin", "tmax", "tmean"], var_name="metric", value_name="value")
        daily_chart = (
            alt.Chart(df_long)
            .mark_line(point=True)
            .encode(
                x=alt.X("date:T", title="Date"),
                y=alt.Y("value:Q", title="Temperature (°C)"),
                color=alt.Color(
                    "metric:N",
                    scale=alt.Scale(
                        domain=["tmin", "tmean", "tmax"],
                        range=["#1f77b4", "#ff7f0e", "#d62728"],
                    ),
                    title="Metric",
                ),
                tooltip=[
                    alt.Tooltip("date:T", title="Date"),
                    alt.Tooltip("metric:N", title="Metric"),
                    alt.Tooltip("value:Q", title="Temperature", format=".1f"),
                ],
            )
            .properties(height=300)
        )
        st.altair_chart(daily_chart, use_container_width=True)
        st.dataframe(dfd[["date", "tmin", "tmax", "tmean"]], use_container_width=True)

st.subheader("Hourly temperature (last 24 hours)")
dfh = load_hourly_last_24(LOCATION_ID)
if dfh.empty:
    st.info("No hourly data yet.")
else:
    st.line_chart(dfh.set_index("timestamp")[["temperature"]])
    st.dataframe(dfh[["timestamp", "temperature"]], use_container_width=True)

st.subheader("Extreme temperature frequency (last 12 months)")
df_history = load_daily_history(LOCATION_ID, months=12)
if df_history.empty:
    st.info("No historical daily data available to compute extremes.")
else:
    df_history["month_label"] = df_history["date"].dt.strftime("%Y-%m")
    df_history["month_sort"] = df_history["date"].dt.to_period("M").dt.to_timestamp()

    def _count_extremes(df: pd.DataFrame, column: str, threshold: float, op) -> pd.DataFrame:
        subset = df[op(df[column], threshold)].copy()
        if subset.empty:
            return pd.DataFrame(columns=["month_label", "month_sort", "days"])
        grouped = (
            subset.groupby(["month_label", "month_sort"])
            .size()
            .reset_index(name="days")
            .sort_values("month_sort")
        )
        return grouped

    cold_counts = _count_extremes(df_history, "tmin", 5, lambda s, val: s < val)
    hot_counts = _count_extremes(df_history, "tmax", 30, lambda s, val: s > val)

    cold_col, hot_col = st.columns(2)

    def _render_pie_altair(df_counts: pd.DataFrame, title: str, empty_msg: str, tooltip_label: str):
        if df_counts.empty:
            st.info(empty_msg)
            return
        if not hasattr(alt.Chart, "mark_arc"):
            st.warning("Current Altair version does not support pie charts.")
            return

        df_plot = df_counts.copy()
        total = df_plot["days"].sum()
        if total <= 0:
            st.info(empty_msg)
            return
        df_plot["percent"] = df_plot["days"] / total
        min_days = df_plot["days"].min()
        max_days = df_plot["days"].max()
        if pd.isna(min_days) or pd.isna(max_days) or min_days == max_days:
            pie_scale = alt.Scale(scheme="redblue")
        else:
            pie_scale = alt.Scale(scheme="redblue", domain=[max_days, min_days])

        chart = (
            alt.Chart(df_plot)
            .mark_arc()
            .encode(
                theta=alt.Theta("days:Q", title="Days"),
                color=alt.Color("days:Q", scale=pie_scale, legend=None),
                detail=alt.Detail("month_label:N"),
                order=alt.Order("month_sort:T"),
                tooltip=[
                    alt.Tooltip("month_label:N", title="Month"),
                    alt.Tooltip("days:Q", title=tooltip_label),
                    alt.Tooltip("percent:Q", title="Share", format=".1%"),
                ],
            )
            .properties(title=title, width=500, height=500)
        )
        st.altair_chart(chart, use_container_width=True)

    with cold_col:
        _render_pie_altair(
            cold_counts,
            "Days with Tmin < 5 °C",
            "No days with Tmin < 5 °C in the last 12 months.",
            "Days below 5 °C",
        )

    with hot_col:
        _render_pie_altair(
            hot_counts,
            "Days with Tmax > 30 °C",
            "No days with Tmax > 30 °C in the last 12 months.",
            "Days above 30 °C",
        )
