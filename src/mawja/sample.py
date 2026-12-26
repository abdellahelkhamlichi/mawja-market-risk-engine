"""A small invented market, so that everything can be tried without downloading anything. Nothing here is a real price."""

from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd

WEIGHTS = {"SHARES": 0.40, "FAR_SHARES": 0.15, "BONDS": 0.25, "GOLD": 0.10, "OIL": 0.10}


@lru_cache
def prices(days: int = 1500, seed: int = 12) -> pd.DataFrame:
    g = np.random.default_rng(seed)
    names = list(WEIGHTS)
    c = np.array([[1, .75, -.3, 0, .3], [.75, 1, -.2, .1, .35], [-.3, -.2, 1, .2, -.15], [0, .1, .2, 1, .15], [.3, .35, -.15, .15, 1]])
    z = g.standard_normal((days, 5)) @ np.linalg.cholesky(c).T / np.sqrt(g.chisquare(6, days) / 6)[:, None] * np.sqrt(4 / 6)
    base = (np.array([0.011, 0.013, 0.005, 0.010, 0.021])) ** 2
    v, r = base.copy(), np.empty((days, 5))
    for t in range(days):
        r[t] = np.sqrt(v) * z[t] + 0.0002
        v = 0.02 * base + (0.05 + 0.08 * (r[t] < 0)) * r[t] ** 2 + 0.89 * v
    return pd.DataFrame(100 * np.cumprod(1 + r, 0), columns=names, index=pd.bdate_range(end="2026-12-18", periods=days))
