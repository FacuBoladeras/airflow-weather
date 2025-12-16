import requests
import pandas as pd

from datetime import datetime, date, timezone

OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
OPEN_METEO_ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"


def fetch_daily_weather(lat: float, lon: float, start_date: str, end_date: str) -> pd.DataFrame:
    """
    Returns dataframe with columns: date, tmin, tmax, tmean
    """
    start_dt = datetime.fromisoformat(start_date).date()
    end_dt = datetime.fromisoformat(end_date).date()
    today = date.today()
    base_url = OPEN_METEO_ARCHIVE_URL if end_dt <= today else OPEN_METEO_FORECAST_URL

    params = {
        "latitude": lat,
        "longitude": lon,
        "daily": "temperature_2m_min,temperature_2m_max,temperature_2m_mean",
        "timezone": "UTC",
        "start_date": start_date,
        "end_date": end_date,
    }
    r = requests.get(base_url, params=params, timeout=40)
    r.raise_for_status()
    data = r.json()

    daily = data.get("daily", {})
    df = pd.DataFrame(
        {
            "date": daily.get("time", []),
            "tmin": daily.get("temperature_2m_min", []),
            "tmax": daily.get("temperature_2m_max", []),
            "tmean": daily.get("temperature_2m_mean", []),
        }
    )
    return df


def fetch_hourly_weather(lat: float, lon: float, start_dt: datetime, end_dt: datetime) -> pd.DataFrame:
    """
    Returns dataframe with columns: timestamp, temperature for the requested window (UTC).
    """
    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": "temperature_2m",
        "timezone": "UTC",
        "start_date": start_dt.date().isoformat(),
        "end_date": end_dt.date().isoformat(),
    }
    r = requests.get(OPEN_METEO_FORECAST_URL, params=params, timeout=40)
    r.raise_for_status()
    data = r.json()

    hourly = data.get("hourly", {})
    df = pd.DataFrame(
        {
            "timestamp": hourly.get("time", []),
            "temperature": hourly.get("temperature_2m", []),
        }
    )
    if df.empty:
        return df

    df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce", utc=True)
    df = df.dropna(subset=["timestamp"])
    start_utc = start_dt.astimezone(timezone.utc) if start_dt.tzinfo else start_dt.replace(tzinfo=timezone.utc)
    end_utc = end_dt.astimezone(timezone.utc) if end_dt.tzinfo else end_dt.replace(tzinfo=timezone.utc)
    mask = (df["timestamp"] >= start_utc) & (df["timestamp"] <= end_utc)
    df = df.loc[mask]
    df = df.sort_values("timestamp").reset_index(drop=True)
    df["timestamp"] = df["timestamp"].dt.tz_convert(None).dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    return df
