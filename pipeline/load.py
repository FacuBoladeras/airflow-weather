from db.dynamodb import put_daily_item, put_month_item, put_hourly_item
from pipeline.transform import monthly_from_daily


def upsert_daily_and_monthly(location_id: str, df_daily, source: str = "open-meteo"):
    # daily upsert
    for _, row in df_daily.iterrows():
        put_daily_item(
            location_id=location_id,
            date_str=row["date_str"],
            tmin=row["tmin"],
            tmax=row["tmax"],
            tmean=row["tmean"],
            source=source,
        )

    # monthly upsert (solo para meses tocados en la ventana)
    df_month = monthly_from_daily(df_daily)
    for _, row in df_month.iterrows():
        put_month_item(
            location_id=location_id,
            ym=row["ym"],
            tmean_month=row["tmean_month"],
            source=source,
        )


def upsert_hourly(location_id: str, df_hourly, source: str = "open-meteo"):
    for _, row in df_hourly.iterrows():
        put_hourly_item(
            location_id=location_id,
            timestamp=row["timestamp_str"],
            temperature=row["temperature"],
            source=source,
        )
