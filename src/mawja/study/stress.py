"""A stress test is a forecast too: when shares did fall, was the loss on the rest of the portfolio the one announced?

Stretches of 20 days in which American shares lost at least 5% (no overlap). On the evening before, the only thing given is the fall of the shares to
come. Four ways to guess the loss on the whole portfolio are compared with the loss that came.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from mawja import data
from mawja.models import dependence, methods
from mawja.stress import scenarios as S

DAYS, FALL = 20, -0.05
WAYS = {"alone": "only the shares move", "today": "links of the last days", "bad_days": "links of the bad days", "one": "all links pushed to one"}


def covariance_tonight(returns: pd.DataFrame) -> pd.DataFrame:
    """Volatilities and correlations of tomorrow, from the main method."""
    r = returns.to_numpy(float)[-methods.WINDOW:]
    f = methods.estimate(r, np.ones(r.shape[1]) / r.shape[1], {"mawja"})
    z, s = methods.shocks(r, f.assets)
    c = dependence.path(z, *f.ties)[-1]
    return pd.DataFrame(c * np.outer(s[-1], s[-1]), returns.columns, returns.columns)


def falls(r: pd.Series, first: str, last: str) -> list[int]:
    """Rows on the evening before each stretch, the largest falls first, without overlap."""
    path = np.log1p(r).cumsum()
    move = np.expm1(path.shift(-DAYS) - path)
    move = move[(move.index >= first) & (move.index <= last) & (move <= FALL)]
    out: list[int] = []
    for day in move.sort_values().index:
        at = r.index.get_loc(day)
        if all(abs(at - o) >= DAYS for o in out):
            out.append(at)
    return sorted(out)


def run(first: str, last: str, driver: str = "SPY", portfolio: str = "world") -> pd.DataFrame:
    r, w = data.returns(portfolio), data.weights(portfolio)
    rows = []
    for at in falls(r[driver], first, last):
        past, after = r.iloc[:at + 1], r.iloc[at + 1:at + 1 + DAYS]
        real = (1 + after).prod() - 1
        shock = {driver: float(real[driver])}
        now = covariance_tonight(past)
        signs = np.sign(past.iloc[-250:].corr()[driver])
        bad = S.covariance_of_bad_days(past, driver)
        guess = {"alone": pd.Series(0.0, r.columns) + pd.Series(shock).reindex(r.columns).fillna(0), "today": S.spread(shock, now),
                 "bad_days": S.spread(shock, bad), "one": S.together(shock, now, signs)}
        rows.append({"first": r.index[at], "last": after.index[-1], "shares": shock[driver], "loss": -float(real @ w)} |
                    {k: -float(v @ w) for k, v in guess.items()} | {"doubt": S.doubt([driver], bad, w, DAYS)})
    return pd.DataFrame(rows)


def inside(d: pd.DataFrame, width: float = 1.645) -> dict:
    """How often the loss falls in the 90% range drawn around the guess `bad_days`."""
    ok = (d["loss"] - d["bad_days"]).abs() <= width * d["doubt"]
    return {"inside": int(ok.sum()), "events": len(d), "worse_than_range": int((d["loss"] > d["bad_days"] + width * d["doubt"]).sum())}


def summary(d: pd.DataFrame) -> list[dict]:
    return [{"way": k, "error": float((d[k] - d["loss"]).abs().mean()), "bias": float((d[k] - d["loss"]).mean()),
             "too_low": int((d[k] < d["loss"]).sum()), "events": len(d)} for k in WAYS]
