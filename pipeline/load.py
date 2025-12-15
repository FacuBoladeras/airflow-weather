from app.dynamodb import put_daily_item, put_month_item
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
