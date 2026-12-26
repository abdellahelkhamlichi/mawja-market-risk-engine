"""Forecast tomorrow's variance from variances measured every five minutes.

Corsi's model (2009): the logarithm of tomorrow's variance is a straight line of the last day, the last week and the last month.
Other signals known tonight can be added: the VIX, the tone of the newspapers.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def table(rv: pd.Series, extra: dict[str, pd.Series] | None = None) -> pd.DataFrame:
    """One row per day: `next`, the variance of the next session, and what is known tonight. An extra signal takes its last value known."""
    x = np.log(rv)
    d = pd.DataFrame({"day": x, "week": x.rolling(5).mean(), "month": x.rolling(22).mean()})
    for name, s in (extra or {}).items():
        d[name] = s.sort_index().reindex(d.index.union(s.index)).ffill(limit=10).reindex(d.index)
    d["next"] = rv.shift(-1)
    return d.dropna()


def forecast(d: pd.DataFrame, use: list[str], first: str, last: str, window: int = 1000, every: int = 21) -> pd.Series:
    """Least squares on the last `window` days, again every month. `exp(mean + half the variance)` brings the logarithm back to a variance."""
    x = np.column_stack([np.ones(len(d))] + [d[u] for u in use])
    y = np.log(d["next"].to_numpy())
    out, b, s = {}, None, 0.0
    at = np.flatnonzero((d.index >= first) & (d.index <= last))
    for i, t in enumerate(at):
        if t < 250:
            continue
        if b is None or i % every == 0:
            low = max(0, t - window)                      # the answer of row t-1 is known tonight, the one of row t is not
            b, *_ = np.linalg.lstsq(x[low:t], y[low:t], rcond=None)
            s = float(np.var(y[low:t] - x[low:t] @ b))
        out[d.index[t]] = float(np.exp(x[t] @ b + s / 2))
    return pd.Series(out)


def qlike(real: np.ndarray, said: np.ndarray) -> np.ndarray:
    """Patton's loss (2011): zero when right, more severe when the variance announced is too low."""
    q = real / said
    return q - np.log(q) - 1
