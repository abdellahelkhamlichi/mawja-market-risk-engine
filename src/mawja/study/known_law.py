"""Can the judge be trusted? Everything is tried first on simulated markets, where the true risk of each day is known.

1. The tests: how often do they accuse a perfect forecast, and how often do they catch a wrong one, after one year and after thirteen?
2. The methods: how far are they from the true VaR?
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from numba import njit
from scipy import stats

from mawja.backtest import tests
from mawja.models import methods

NU = 6.0
TRUE = {"omega": 1.2e-6, "alpha": 0.02, "gamma": 0.12, "beta": 0.90}


@njit(cache=True)
def _garch(z, omega, alpha, gamma, beta):
    r, v = np.empty(len(z)), np.empty(len(z))
    v[0] = omega / (1 - alpha - gamma / 2 - beta)
    for t in range(len(z)):
        r[t] = np.sqrt(v[t]) * z[t]
        if t + 1 < len(z):
            v[t + 1] = omega + (alpha + (gamma if r[t] < 0 else 0.0)) * r[t] ** 2 + beta * v[t]
    return r, np.sqrt(v)


def market(days: int, seed: int) -> tuple[np.ndarray, np.ndarray]:
    """Returns of an invented index, and the true volatility of each day."""
    g = np.random.default_rng(seed)
    z = g.standard_t(NU, days + 500) * np.sqrt((NU - 2) / NU)
    r, s = _garch(z, **TRUE)
    return r[500:], s[500:]


def power(days: int, worlds: int = 2000, seed: int = 1) -> list[dict]:
    """Share of the worlds where a forecast is refused at the 5% level. `factor` 1.0 is the truth, 0.8 a wall 20% too low."""
    k = np.sqrt((NU - 2) / NU)
    q99, q975 = stats.t.ppf(0.99, NU) * k, stats.t.ppf(0.975, NU) * k
    e975 = stats.t.pdf(stats.t.ppf(0.975, NU), NU) / 0.025 * (NU + stats.t.ppf(0.975, NU) ** 2) / (NU - 1) * k
    g = np.random.default_rng(seed)
    out = []
    for name, factor, normal in (("true", 1.0, False), ("10% too low", 0.9, False), ("20% too low", 0.8, False), ("30% too low", 0.7, False),
                                 ("bell curve", 1.0, True)):
        v99, v975, e = (stats.norm.ppf(0.99), stats.norm.ppf(0.975), stats.norm.pdf(stats.norm.ppf(0.975)) / 0.025) if normal else (
            factor * q99, factor * q975, factor * e975)
        hit = np.zeros(4)
        for _ in range(worlds):
            z = g.standard_t(NU, days) * k
            b = z > v99
            hit += [tests.count(b, 0.99)["p"] < 0.05, tests.shortfall(z, np.full(days, v975), np.full(days, e), 0.975, draws=400)["p"] < 0.05,
                    tests.light(b)["green"] < 1 if days == 250 else np.nan, tests.light(b)["red"] > 0 if days == 250 else np.nan]
        a = hit / worlds
        out.append({"forecast": name, "days": days, "count": a[0], "shortfall": a[1], "not_green": a[2], "red": a[3]})
    return out


def distance(worlds: int = 6, days: int = 2500, seed: int = 100) -> list[dict]:
    """Average gap with the true VaR of the day, in % of it, after 1,000 days of history."""
    k = np.sqrt((NU - 2) / NU)
    q = stats.t.ppf(0.99, NU) * k
    rows = []
    for i in range(worlds):
        r, s = market(days, seed + i)
        idx = pd.bdate_range("2000-01-03", periods=days)
        d = methods.replay(pd.DataFrame({"x": r}, index=idx), pd.Series({"x": 1.0}), str(idx[1000].date()), str(idx[-1].date()), methods.ALONE)
        d["true"] = d["day"].map(pd.Series(s * q, index=idx))
        rows.append(d.assign(gap=(d["var99"] / d["true"] - 1).abs(), bias=d["var99"] / d["true"] - 1, beyond=d["loss"] > d["var99"]))
    g = pd.concat(rows).groupby("method")
    return [{"method": m, "gap": float(g["gap"].mean()[m]), "bias": float(g["bias"].mean()[m]), "beyond": float(g["beyond"].mean()[m])} for m in methods.ALONE]


def run() -> dict:
    return {"power": power(250) + power(3300, worlds=500), "distance": distance()}
