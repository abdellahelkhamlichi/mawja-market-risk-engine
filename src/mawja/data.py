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


def official(name: str) -> pd.Series:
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


def join(old: pd.Series, official: pd.Series) -> pd.Series:
    """The long file, then the official one, brought to the same level on the day where they meet."""
    old = old.loc[old.index <= SWITCH]
    start = official.index[official.index >= old.index[-1]][0]
    return pd.concat([old, official.loc[official.index > start] * (old.iloc[-1] / official.loc[start])])


def shares(names: tuple[str, ...]) -> pd.DataFrame:
    """Shares of Casablanca on the days of the index."""
    out = {t: join(_long(t), official(t)) for t in names}
    days = masi().index
    return pd.DataFrame(out).reindex(days[days >= "2012-03-26"])


@lru_cache
def casablanca_prices() -> pd.DataFrame:
    """The eight shares. A day without a trade is empty here, and keeps the last price in `returns`."""
    return shares(tuple(settings()["portfolios"]["casablanca"]["weights"]))


def many_shares() -> pd.DataFrame:
    """The most traded shares of the official file, by money traded in its first 250 days, those already used left out."""
    rule = settings()["second_test"]
    used = {*settings()["portfolios"]["casablanca"]["weights"], *rule["quiet_shares"]}
    prices, money = {}, {}
    for f in sorted(path("casablanca_official", "").glob("*_ajuste.csv")):
        t = f.name.removesuffix("_ajuste.csv")
        d = pd.read_csv(f)
        if t in used or len(d) < 700:
            continue
        d.index = pd.to_datetime(d["seance"], dayfirst=True)
        prices[t] = pd.to_numeric(d["dernierCours"], errors="coerce").where(lambda p: p > 0).dropna().sort_index()
        money[t] = pd.to_numeric(d["volumeEchanges"], errors="coerce").sort_index().iloc[:250].sum()
    keep = sorted(money, key=money.get, reverse=True)[:rule["many_shares"]]
    days = masi().index
    return pd.DataFrame({t: prices[t] for t in keep}).reindex(days[days >= SWITCH])


@lru_cache
def prices(portfolio: str) -> pd.DataFrame:
    """`world`, `casablanca`, and the three of the second test: `funds`, `quiet`, `many`."""
    rule = settings()["second_test"]
    if portfolio == "world":
        return world_prices()
    if portfolio == "funds":
        return pd.DataFrame({t: _bars(t)["close"] for t in rule["funds"]}).loc["2007-04-11":].dropna()
    table = {"casablanca": casablanca_prices, "quiet": lambda: shares(tuple(rule["quiet_shares"])), "many": many_shares}[portfolio]()
    return table.ffill().dropna()


def returns(portfolio: str) -> pd.DataFrame:
    r = prices(portfolio).pct_change().iloc[1:]
    if portfolio in ("world", "funds"):
        return r
    return r.where(r.abs() < 0.25, 0.0)          # the exchange stops a share at 10%: more than 25% is a split or a repayment, not a move


def traded() -> pd.DataFrame:
    return casablanca_prices().notna()


def weights(portfolio: str) -> pd.Series:
    if portfolio in settings()["portfolios"]:
        return pd.Series(settings()["portfolios"][portfolio]["weights"], dtype=float)
    names = prices(portfolio).columns
    return pd.Series(1 / len(names), names)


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
