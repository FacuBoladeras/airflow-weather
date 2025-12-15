import os
from datetime import datetime, timedelta, timezone

from airflow.decorators import dag, task

from pipeline.extract import fetch_daily_weather
from pipeline.transform import add_month_key
from pipeline.load import upsert_daily_and_monthly


def _env_float(name: str, default: float) -> float:
    return float(os.getenv(name, default))


def _env_int(name: str, default: int) -> int:
    return int(os.getenv(name, default))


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
        lat = _env_float("LAT", -31.732)
        lon = _env_float("LON", -60.529)

        end = datetime.now(timezone.utc).date()
        start = end - timedelta(days=reprocess_days)

        df = fetch_daily_weather(
            lat=lat,
            lon=lon,
            start_date=str(start),
            end_date=str(end),
        )
        return df.to_dict(orient="records")

    @task
    def transform(records):
        import pandas as pd
        from pipeline.transform import add_month_key

        if not records:
            return []

        df = pd.DataFrame(records)
        df = add_month_key(df)

        # IMPORTANT: no retornar columnas con Timestamp (como "date")
        df = df[["date_str", "ym", "tmin", "tmax", "tmean"]]

        # NaN -> None para que JSON no falle
        df = df.where(pd.notnull(df), None)

        return df.to_dict(orient="records")


    @task
    def load(records):

        if not records:
            return {"rows_daily": 0}

        import pandas as pd
        location_id = os.getenv("LOCATION_ID", "ARG_PARANA")
        df = pd.DataFrame(records)
        upsert_daily_and_monthly(location_id=location_id, df_daily=df, source="open-meteo")
        return {"rows_daily": len(df)}

    load(transform(extract_window()))


climate_daily_dag()
