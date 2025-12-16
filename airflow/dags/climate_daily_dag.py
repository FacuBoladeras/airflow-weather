import os
import calendar
from datetime import datetime, timedelta, timezone

from airflow.decorators import dag, task

from pipeline.extract import fetch_daily_weather, fetch_hourly_weather
from pipeline.transform import add_month_key, prepare_hourly
from pipeline.load import upsert_daily_and_monthly, upsert_hourly


def _env_float(name: str, default: float) -> float:
    return float(os.getenv(name, default))


def _env_int(name: str, default: int) -> int:
    return int(os.getenv(name, default))

def _months_back(day, months: int):
    """Return a date that is <months> before *day* (keeping day-of-month when possible)."""
    if months <= 0:
        return day

    year = day.year
    month = day.month - months
    while month <= 0:
        month += 12
        year -= 1

    last_day = calendar.monthrange(year, month)[1]
    day_value = min(day.day, last_day)
    return day.replace(year=year, month=month, day=day_value)


@dag(
    dag_id="climate_daily_dag",
    schedule="@daily",
    start_date=datetime(2025, 12, 1),
    catchup=False,
    tags=["climate", "demo"],
)
def climate_daily_dag():
    @task
    def extract_window():
        # Reprocess last N days (inclusive)
        reprocess_days = _env_int("REPROCESS_DAYS", 3)
        lookback_months = _env_int("LOOKBACK_MONTHS", 12)
        hourly_window = _env_int("HOURLY_WINDOW_HOURS", 24)
        lat = _env_float("LAT", -31.732)
        lon = _env_float("LON", -60.529)

        now_utc = datetime.now(timezone.utc)
        end_date = now_utc.date()
        start_from_days = end_date - timedelta(days=reprocess_days)
        start_from_months = _months_back(end_date, lookback_months)
        start = min(start_from_days, start_from_months)
        hourly_start = now_utc - timedelta(hours=hourly_window)

        df_daily = fetch_daily_weather(
            lat=lat,
            lon=lon,
            start_date=str(start),
            end_date=str(end_date),
        )
        df_hourly = fetch_hourly_weather(
            lat=lat,
            lon=lon,
            start_dt=hourly_start,
            end_dt=now_utc,
        )
        return {
            "daily": df_daily.to_dict(orient="records"),
            "hourly": df_hourly.to_dict(orient="records"),
        }

    @task
    def transform(payload):
        import pandas as pd
        from pipeline.transform import add_month_key, prepare_hourly

        if not payload:
            return {}

        out = {}

        daily_records = payload.get("daily", [])
        if daily_records:
            df = pd.DataFrame(daily_records)
            df = add_month_key(df)
            df = df[["date_str", "ym", "tmin", "tmax", "tmean"]]
            df = df.where(pd.notnull(df), None)
            out["daily"] = df.to_dict(orient="records")

        hourly_records = payload.get("hourly", [])
        if hourly_records:
            dfh = pd.DataFrame(hourly_records)
            dfh = prepare_hourly(dfh)
            dfh = dfh[["timestamp_str", "temperature"]]
            dfh = dfh.where(pd.notnull(dfh), None)
            out["hourly"] = dfh.to_dict(orient="records")

        return out


    @task
    def load(records):
        import pandas as pd
        location_id = os.getenv("LOCATION_ID", "ARG_PARANA")

        if not records:
            return {"rows_daily": 0, "rows_hourly": 0}

        stats = {"rows_daily": 0, "rows_hourly": 0}

        daily_records = records.get("daily")
        if daily_records:
            df_daily = pd.DataFrame(daily_records)
            upsert_daily_and_monthly(location_id=location_id, df_daily=df_daily, source="open-meteo")
            stats["rows_daily"] = len(df_daily)

        hourly_records = records.get("hourly")
        if hourly_records:
            df_hourly = pd.DataFrame(hourly_records)
            upsert_hourly(location_id=location_id, df_hourly=df_hourly, source="open-meteo")
            stats["rows_hourly"] = len(df_hourly)

        return stats

    load(transform(extract_window()))


climate_daily_dag()
