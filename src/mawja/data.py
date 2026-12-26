"""Daily returns of the portfolios and of the markets, from the pinned files.

A return is today's price over yesterday's, minus one. A loss is a positive number everywhere else in the program.
"""

from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd

from mawja.config import settings
from mawja.source import path

SWITCH = pd.Timestamp("2023-12-21")          # from this day on, the official file of the Casablanca exchange


def _bars(ticker: str) -> pd.DataFrame:
    d = pd.read_parquet(path("etf", f"raw__equity__YF_{ticker}.parquet"))
    return d.assign(day=pd.to_datetime(d["timestamp_utc"])).set_index("day")[["open", "high", "low", "close"]].astype(float)


@lru_cache
def world_prices() -> pd.DataFrame:
    """Nine funds, adjusted closing prices. The second copy extends the first one after its last day."""
    names = list(settings()["portfolios"]["world"]["weights"])
    first = pd.DataFrame({t: _bars(t)["close"] for t in names})
    second = world_witness()
    ratio = first.iloc[-1] / second.loc[first.index[-1]]
    return pd.concat([first, second.loc[second.index > first.index[-1]] * ratio]).loc["2007-04-11":].dropna()


def world_witness() -> pd.DataFrame:
    names = list(settings()["portfolios"]["world"]["weights"])
    return pd.read_csv(path("etf_witness", "prices.csv"), parse_dates=["date"]).set_index("date")[names].astype(float)


def _long(name: str) -> pd.Series:
    return pd.read_csv(path("casablanca_long", f"{name}.csv"), parse_dates=["Time"]).set_index("Time")["Close"].astype(float)


def _official(name: str) -> pd.Series:
    d = pd.read_csv(path("casablanca_official", f"{name}_ajuste.csv"))
    d.index = pd.to_datetime(d["seance"], dayfirst=True)
    return pd.to_numeric(d["dernierCours"], errors="coerce").dropna().sort_index()


def masi_official() -> pd.Series:
    return pd.read_csv(path("casablanca_official", "MASI_historique.csv"), parse_dates=["date"]).set_index("date")["valeur"].astype(float)


def masi_long() -> pd.Series:
    d = pd.read_csv(path("masi_long", "masi_historique.csv"), encoding="utf-8-sig")
    d.index = pd.to_datetime(d["Date"], dayfirst=True)
    return d["Dernier"].str.replace(".", "", regex=False).str.replace(",", ".", regex=False).astype(float).sort_index()


@lru_cache
def masi() -> pd.Series:
    """Index of the Casablanca exchange, 2005 to December 2026."""
    a, b = masi_long(), masi_official()
    return pd.concat([a.loc[a.index < b.index[0]], b])


@lru_cache
def casablanca_prices() -> pd.DataFrame:
    """Eight shares on the days of the index. A day without a trade keeps the last price: `traded` says which days are real."""
    out = {}
    for t in settings()["portfolios"]["casablanca"]["weights"]:
        a, b = _long(t), _official(t)
        a = a.loc[a.index <= SWITCH]
        start = b.index[b.index >= a.index[-1]][0]
        gap = a.iloc[-1] / b.loc[start]
        out[t] = pd.concat([a, b.loc[b.index > start] * gap])
    days = masi().index
    return pd.DataFrame(out).reindex(days[days >= "2012-03-26"])


def returns(portfolio: str) -> pd.DataFrame:
    prices = world_prices() if portfolio == "world" else casablanca_prices().ffill().dropna()
    return prices.pct_change().iloc[1:]


def traded() -> pd.DataFrame:
    return casablanca_prices().notna()


def weights(portfolio: str) -> pd.Series:
    return pd.Series(settings()["portfolios"][portfolio]["weights"], dtype=float)


@lru_cache
def oxford() -> dict[str, pd.DataFrame]:
    """World indices of the Oxford-Man library, 2000 to February 2022: return from close to close, and variance measured every five minutes."""
    use = ["Symbol", "rv5", "close_price", "open_price", "open_to_close"]
    d = pd.read_csv(path("oxford", "oxfordmanrealizedvolatilityindices.csv"), index_col=0, usecols=lambda c: c in use or c.startswith("Unnamed"))
    d.index = pd.to_datetime(d.index, utc=True).tz_localize(None).normalize()
    out = {}
    for symbol, g in d.groupby("Symbol"):
        g = g.sort_index()
        g = g[~g.index.duplicated() & (g["rv5"] > 0) & (g["close_price"] > 0)]
        g = g.assign(ret=g["close_price"].pct_change(), night=np.log(g["open_price"] / g["close_price"].shift()))
        out[symbol[1:]] = g.iloc[1:]
    return out


@lru_cache
def vix() -> pd.Series:
    d = pd.read_parquet(path("oxford", "VIX.parquet"))
    d.index = pd.to_datetime(d.index)
    return d["close"].astype(float)


@lru_cache
def news() -> pd.Series:
    """Daily tone of American newspapers (Federal Reserve Bank of San Francisco), low when the news is bad."""
    d = pd.read_excel(path("news", "Shapiro_news_sentiment_data.xlsx"), sheet_name="Data")
    return pd.Series(d.iloc[:, 1].astype(float).values, index=pd.to_datetime(d.iloc[:, 0]))
