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
