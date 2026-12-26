"""Rough days can be recognised, but only once they have begun. How much does a study gain by cheating?

Rule: stay out of the market when tomorrow is probably rough. It is played twice: with what was known each evening, then with hindsight, where the
state of a day is read with the days that followed. The second result cannot be obtained by anybody, and it is a common mistake to publish it.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from mawja import data
from mawja.backtest import tests
from mawja.portfolio import regime
from mawja.study.allocation import figures

STATES = 3


def run(first: str, last: str) -> tuple[pd.DataFrame, dict]:
    x = (data.returns("world") @ data.weights("world")).loc[:last]
    f = regime.follow(x, first, last, STATES)
    s = regime.fit(x.to_numpy(), STATES)
    seen = pd.Series(regime.hindsight(x.to_numpy(), s)[:, -1], x.index)
    d = pd.DataFrame({"known": f["rough_tomorrow"].shift(1), "hindsight": seen, "gain": x}).loc[first:last].dropna()
    out = {"states": STATES, "days": len(d), "volatility_of_states": (s.sigma * 252**0.5).tolist(), "stay": np.diag(s.move).tolist()}
    g = d["gain"].to_numpy()
    played = {"hold": g} | {k: g * (d[k] < 0.5).to_numpy() for k in ("known", "hindsight")}
    out["rules"] = [{"name": k} | figures(v) | {"in_market": float(1 if k == "hold" else (d[k] < 0.5).mean())} for k, v in played.items()]
    idx = tests.blocks(len(d), 4000, 60, 9)
    for k in ("known", "hindsight"):
        a, b = played[k][idx], g[idx]
        diff = (a.mean(1) / a.std(1) - b.mean(1) / b.std(1)) * 252**0.5
        out[f"{k}_against_hold"] = [float(np.quantile(diff, q)) for q in (0.025, 0.975)]
    rough = d["known"] >= 0.5
    out["volatility_when_rough"] = float(d.loc[rough, "gain"].std() * 252**0.5)
    out["volatility_otherwise"] = float(d.loc[~rough, "gain"].std() * 252**0.5)
    out["starts"] = delays(d)
    return d, out


def delays(d: pd.DataFrame, length: int = 10) -> list[dict]:
    """For each rough stretch of at least `length` days in hindsight: how many days before it was recognised, and what was lost meanwhile."""
    h = (d["hindsight"] >= 0.5).to_numpy()
    k = (d["known"] >= 0.5).to_numpy()
    rows, t = [], 0
    while t < len(h):
        if not h[t]:
            t += 1
            continue
        end = t
        while end < len(h) and h[end]:
            end += 1
        if end - t >= length:
            late = next((i for i in range(t, end) if k[i]), None)
            stop = end if late is None else late
            lost = float(np.prod(1 + d["gain"].to_numpy()[t:stop]) - 1)
            rows.append({"first": str(d.index[t].date()), "last": str(d.index[end - 1].date()), "days": end - t,
                         "late": None if late is None else late - t, "gain_before_alarm": lost})
        t = end
    return rows
