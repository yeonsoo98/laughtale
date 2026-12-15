import pandas as pd

from laughtale.core.types import Bar


def frame_to_bars(df: pd.DataFrame) -> list[Bar]:
    """Open/High/Low/Close/Volume 컬럼, 날짜 인덱스인 DataFrame → Bar 목록."""
    if df is None or df.empty:
        return []
    df = df.rename(columns=str.lower)
    if "close" not in df and "adj close" in df:
        df["close"] = df["adj close"]
    for col in ("open", "high", "low"):
        if col not in df:
            df[col] = df["close"]
    if "volume" not in df:
        df["volume"] = 0.0
    df = df.dropna(subset=["close"]).sort_index()
    has_adj = "adj close" in df
    return [
        Bar(
            date=pd.Timestamp(idx).date(),
            open=float(r.open), high=float(r.high), low=float(r.low),
            close=float(r.close), volume=float(r.volume or 0),
            adj_close=float(r["adj close"]) if has_adj and pd.notna(r["adj close"]) else None,
        )
        for idx, r in df.iterrows()
    ]
