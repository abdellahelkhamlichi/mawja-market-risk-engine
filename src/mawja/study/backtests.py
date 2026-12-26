"""Every forecast made the evening before, then judged. World mix, Casablanca (index and shares), and 31 markets."""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from mawja import data
from mawja.backtest import tests
from mawja.models import methods, tails
from mawja.study.volatility import SIGNALS
from mawja.volatility import har

FIVE = "five_minutes"


def world(first: str, last: str) -> pd.DataFrame:
    return methods.replay(data.returns("world"), data.weights("world"), first, last)


def shares(first: str = "2013-01-01", last: str = "2026-12-18") -> pd.DataFrame:
    return methods.replay(data.returns("casablanca"), data.weights("casablanca"), first, last)


def replay(portfolio: str, first: str, last: str) -> pd.DataFrame:
    return methods.replay(data.returns(portfolio), data.weights(portfolio), first, last)


def index(first: str = "2006-01-01", last: str = "2026-12-18") -> pd.DataFrame:
    r = data.masi().pct_change().iloc[1:].to_frame("MASI")
    return methods.replay(r, pd.Series({"MASI": 1.0}), first, last, methods.ALONE)


def _market(job: tuple[str, str, str]) -> list[dict]:
    name, first, last = job
    g = data.oxford()[name]
    r = g[["ret"]].dropna()
    if (r.index < first).sum() < methods.LEAST:
        return []
    d = methods.replay(r, pd.Series({"ret": 1.0}), first, last, methods.ALONE)
    # the same main method, the volatility coming from five-minute prices instead of daily returns
    said = har.forecast(har.table(g["rv5"]), SIGNALS["prices"], str(g.index[0].date()), last)
    after = pd.Series(g.index[1:], g.index[:-1])
    said.index = after.reindex(said.index).to_numpy()
    z = (-r["ret"] / np.sqrt(said)).dropna()
    rows = []
    for day in d["day"].unique():
        past = z.loc[:day].iloc[:-1].iloc[-methods.WINDOW:]
        if day not in said.index or len(past) < methods.LEAST or day not in z.index:
            continue
        s = float(np.sqrt(said[day]))
        rows.append((day, FIVE, -float(r["ret"][day]), s, *(s * v for v in tails.extreme(past.to_numpy(), 0.99)),
                     *(s * v for v in tails.extreme(past.to_numpy(), 0.975))))
    d = pd.concat([d, pd.DataFrame(rows, columns=d.columns)])
    common = set.intersection(*(set(x["day"]) for _, x in d.groupby("method")))
    d = d[d["day"].isin(common)]
    return [{"market": name} | row for row in judge(d, leaders=False)]


def markets(first: str, last: str) -> pd.DataFrame:
    with ProcessPoolExecutor(2) as pool:
        return pd.DataFrame([row for part in pool.map(_market, [(n, first, last) for n in data.oxford()]) for row in part])


def capital(var99: np.ndarray, beyond: np.ndarray) -> float:
    """Average capital under the Basel rule: ten days, 60-day average of the VaR, and a multiplier that grows with the days beyond of the last year."""
    v = pd.Series(var99).rolling(60, min_periods=1).mean().to_numpy()
    k = pd.Series(beyond.astype(int)).rolling(250, min_periods=1).sum().shift(1, fill_value=0).to_numpy().astype(int)
    return float(np.mean([tests.multiplier(a) * b for a, b in zip(k, v, strict=True)]) * 10**0.5)


def judge(d: pd.DataFrame, leaders: bool = True) -> list[dict]:
    names = [m for m in [*methods.METHODS, FIVE] if m in set(d["method"])]
    part = {m: d[d["method"] == m].sort_values("day") for m in names}
    s = {m: tests.score(*(x[c].to_numpy() for c in ("loss", "var975", "es975")), 0.975) for m, x in part.items()}
    best = tests.leaders(s) if leaders else {}
    rows = []
    for m, x in part.items():
        loss, v99, v975, es = (x[c].to_numpy() for c in ("loss", "var99", "var975", "es975"))
        b = loss > v99
        rows.append({"method": m, "days": len(x), "count": tests.count(b, 0.99), "order": tests.order(b), "light": tests.light(b),
                     "beyond975": tests.count(loss > v975, 0.975), "shortfall": tests.shortfall(loss, v975, es, 0.975), "score": float(s[m].mean()),
                     "against_history": tests.compare(s[m], s["history"]) if m != "history" else None,
                     "against_filtered": tests.compare(s[m], s["filtered"]) if m != "filtered" and "filtered" in s else None, "set": best.get(m),
                     "var99": float(v99.mean()), "es975": float(es.mean()), "capital": capital(v99, b)})
    return rows


def flat(rows: list[dict]) -> pd.DataFrame:
    """One line per method, for people."""
    return pd.DataFrame([{"method": r["method"], "days": r["days"], "beyond": r["count"]["beyond"], "expected": round(r["count"]["expected"], 1),
                          "p_count": r["count"]["p"], "p_order": r["order"]["p"], "red": r["light"]["red"], "worst": r["light"]["worst"],
                          "p_shortfall": r["shortfall"]["p"], "z": r["shortfall"]["z"], "score": r["score"],
                          "p_history": r["against_history"]["p"] if r["against_history"] else np.nan, "set": r["set"],
                          "var99": r["var99"], "capital": r["capital"]} for r in rows])
