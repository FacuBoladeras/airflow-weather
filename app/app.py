import os
from datetime import datetime

import pandas as pd
import streamlit as st

# Local dev: load .env if present (HF Spaces uses Secrets, so this is harmless there)
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
except Exception:
    pass

from dynamodb import query_items

st.set_page_config(page_title="Climate Dashboard", layout="wide")

LOCATION_ID = os.getenv("LOCATION_ID", "ARG_PARANA")

st.title("🌤️ Climate Dashboard")
st.caption(f"Location: {LOCATION_ID}")

@st.cache_data(ttl=600)
def load_daily_month_current(location_id: str) -> pd.DataFrame:
    now = datetime.utcnow()
    ym = now.strftime("%Y-%m")
    items = query_items(location_id, f"DAY#{ym}")
    df = pd.DataFrame(items)

    if df.empty:
        return df

    # Parse date safely
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna(subset=["date"]).sort_values("date")

    # DynamoDB Decimals → float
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

    # month like "YYYY-MM" -> datetime
    df["month"] = pd.to_datetime(df["month"] + "-01", errors="coerce")
    df = df.dropna(subset=["month"]).sort_values("month")

    if "tmean_month" in df.columns:
        df["tmean_month"] = df["tmean_month"].astype(float)

    return df.tail(12)

col1, col2 = st.columns(2)

with col1:
    st.subheader("Daily temperatures (current month)")
    dfd = load_daily_month_current(LOCATION_ID)
    if dfd.empty:
        st.info("No data yet. Run the Airflow DAG to populate DynamoDB.")
    else:
        st.line_chart(dfd.set_index("date")[["tmin", "tmax", "tmean"]])
        st.dataframe(dfd[["date", "tmin", "tmax", "tmean"]], use_container_width=True)

with col2:
    st.subheader("Monthly mean temperature (last 12 months)")
    dfm = load_month_last_12(LOCATION_ID)
    if dfm.empty:
        st.info("No monthly data yet.")
    else:
        st.bar_chart(dfm.set_index("month")[["tmean_month"]])
        st.dataframe(dfm[["month", "tmean_month"]], use_container_width=True)
