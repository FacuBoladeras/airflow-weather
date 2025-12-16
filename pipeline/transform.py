import pandas as pd


def add_month_key(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["date"] = pd.to_datetime(out["date"])
    out["ym"] = out["date"].dt.strftime("%Y-%m")
    out["date_str"] = out["date"].dt.strftime("%Y-%m-%d")
    return out


def monthly_from_daily(df: pd.DataFrame) -> pd.DataFrame:
    """
    From daily rows → monthly mean of tmean (simple demo metric)
    """
    tmp = df.copy()
    tmp["tmean"] = pd.to_numeric(tmp["tmean"], errors="coerce")
    g = tmp.groupby("ym", as_index=False)["tmean"].mean()
    g = g.rename(columns={"tmean": "tmean_month"})
    return g


def prepare_hourly(df: pd.DataFrame) -> pd.DataFrame:
    """
    Normalize hourly dataframe:
      - ensure timestamps parsed & sorted
      - temperature numeric
      - add timestamp_str for Dynamo writes
    """
    out = df.copy()
    out["timestamp"] = pd.to_datetime(out["timestamp"], errors="coerce")
    out = out.dropna(subset=["timestamp"])
    out = out.sort_values("timestamp")
    out["temperature"] = pd.to_numeric(out["temperature"], errors="coerce")
    out["timestamp_str"] = out["timestamp"].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    return out
