import requests
import pandas as pd


OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"


def fetch_daily_weather(lat: float, lon: float, start_date: str, end_date: str) -> pd.DataFrame:
    """
    Returns dataframe with columns: date, tmin, tmax, tmean
    """
    params = {
        "latitude": lat,
        "longitude": lon,
        "daily": "temperature_2m_min,temperature_2m_max,temperature_2m_mean",
        "timezone": "UTC",
        "start_date": start_date,
        "end_date": end_date,
    }
    r = requests.get(OPEN_METEO_URL, params=params, timeout=40)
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
