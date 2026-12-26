"""Two questions on variances measured every five minutes (Oxford-Man library).

1. On 31 markets, which forecast of tomorrow's variance is the best: daily returns only (RiskMetrics, GARCH) or five-minute returns?
2. On American shares, does the tone of the newspapers add anything to what prices and the VIX already say?
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from mawja import data
from mawja.backtest import tests
from mawja.models import garch
from mawja.volatility import har

ONLY = {"ewma": "RiskMetrics", "garch": "GARCH with a leverage effect", "har": "Five-minute variances"}
SIGNALS = {
    "prices": ["day", "week", "month"],
    "prices + news": ["day", "week", "month", "news", "news_change"],
    "prices + VIX": ["day", "week", "month", "vix"],
    "prices + VIX + news": ["day", "week", "month", "vix", "news", "news_change"],
}


def from_returns(g: pd.DataFrame, first: str, last: str) -> pd.DataFrame:
    """Daily-return forecasts, rescaled on the past so that they speak of the same thing: the variance of the session, without the night."""
    r, rv = g["ret"].to_numpy(), g["rv5"].to_numpy()
    n = len(r)
    ewma = np.empty(n + 1)
    ewma[0] = np.mean(r[:75] ** 2)
    for t in range(n):
        ewma[t + 1] = 0.94 * ewma[t] + 0.06 * r[t] ** 2
    at = np.flatnonzero((g.index >= first) & (g.index <= last))
    rows, f = {}, None
    for i, t in enumerate(at[:-1]):
        if t < 250:
            continue
        low = max(0, t + 1 - 1000)
        if f is None or i % 21 == 0:
            f = garch.fit(r[low:t + 1], leverage=True, student=False)
            start = low
        v = garch.variances(r[start:t + 1], f)
        k = rv[start:t + 1].mean()
        rows[g.index[t]] = (ewma[t + 1] * k / ewma[start:t + 1].mean(), v[-1] * k / v[:-1].mean())
    return pd.DataFrame.from_dict(rows, orient="index", columns=["ewma", "garch"])


def markets(first: str, last: str) -> pd.DataFrame:
    rows = []
    for name, g in data.oxford().items():
        d = har.table(g["rv5"])
        if (d.index < first).sum() < 250:
            continue
        say = from_returns(g, first, last)
        say["har"] = har.forecast(d, SIGNALS["prices"], first, last)
        say = say.join(d["next"]).dropna()
        s = {k: har.qlike(say["next"].to_numpy(), say[k].to_numpy()) for k in ONLY}
        c = tests.compare(s["har"], s["garch"])
        rows.append({"market": name, "days": len(say)} | {k: float(v.mean()) for k, v in s.items()} | {"t_har_garch": c["t"], "p_har_garch": c["p"]})
    return pd.DataFrame(rows)


def news(first: str, last: str, market: str = "SPX", delay: int = 1) -> dict:
    """`delay` in calendar days: 1 is generous, the index being published once a week. The change is over the last 7 days."""
    tone = data.news()
    tone = pd.Series(tone.to_numpy(), tone.index + pd.Timedelta(days=delay))          # a new series: the first study moved the same one twice
    extra = {"news": tone, "news_change": tone - tone.shift(7), "vix": np.log(data.vix())}
    d = har.table(data.oxford()[market]["rv5"], extra)
    say = {k: har.forecast(d, use, first, last) for k, use in SIGNALS.items()}
    real = d["next"].reindex(say["prices"].index).to_numpy()
    s = {k: har.qlike(real, v.to_numpy()) for k, v in say.items()}
    pairs = {"news, prices known": ("prices + news", "prices"), "VIX, prices known": ("prices + VIX", "prices"),
             "news, prices and VIX known": ("prices + VIX + news", "prices + VIX")}
    return {"market": market, "delay": delay, "days": len(real), "loss": {k: float(v.mean()) for k, v in s.items()},
            "adds": [{"what": k, "gain": float(1 - s[a].mean() / s[b].mean())} | tests.compare(s[a], s[b]) for k, (a, b) in pairs.items()]}
