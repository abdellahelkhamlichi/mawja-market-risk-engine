"""The methods that are compared. Each one sees the past only, and says how bad tomorrow can be for the portfolio held tonight.

    history      the last 500 days replayed as they were
    normal       moving volatility and correlations (RiskMetrics, 0.94), bell curve
    garch_t      GARCH on the portfolio, Student-t tails
    filtered     the shocks of the past, divided by the volatility of their day, multiplied by the volatility of today
    extreme      the same, with a law for the worst shocks that goes beyond what was seen
    simulated    each position has its own volatility and tails, tied together by moving correlations; 20,000 days are drawn
    scenarios    each past day is replayed for all the positions together, with the volatilities and the correlations of today
    mawja        `scenarios`, then `extreme` on the result: the main method. With one position only, it is `extreme`

Losses are positive, in share of the value of the portfolio.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats

from mawja.models import dependence, garch, tails

METHODS = ["history", "normal", "garch_t", "filtered", "extreme", "simulated", "scenarios", "mawja"]
ALONE = ["history", "normal", "garch_t", "filtered", "mawja"]          # the methods that make sense for one index
LEVELS = (0.99, 0.975)
WINDOW = 1000            # days used to fit
SHORT = 500              # days replayed by `history`
LEAST = 250              # no forecast with less
DRAWS = 20_000


@dataclass
class Fitted:
    """Parameters estimated on one day, used until the next estimation."""
    portfolio_t: garch.Garch | None = None
    portfolio_n: garch.Garch | None = None
    assets: list[garch.Garch] | None = None
    ties: tuple[np.ndarray, float, float] | None = None
    nu: float = 8.0
    first: int = 0       # first row of the window


def estimate(r: np.ndarray, w: np.ndarray, use: set[str]) -> Fitted:
    p = r @ w
    out = Fitted()
    if "garch_t" in use:
        out.portfolio_t = garch.fit(p, leverage=False, student=True)
    if use & {"filtered", "extreme"} or ("mawja" in use and r.shape[1] == 1):
        out.portfolio_n = garch.fit(p, leverage=True, student=False)
    if use & {"simulated", "scenarios", "mawja"} and r.shape[1] > 1:
        out.assets = [garch.fit(r[:, i], leverage=True, student=True) for i in range(r.shape[1])]
        z = shocks(r, out.assets)[0]
        out.ties = dependence.fit(z)
        out.nu = float(np.clip(np.median([min(g.nu, 30) for g in out.assets]), 3, 30))
    return out


def shocks(r: np.ndarray, assets: list[garch.Garch]) -> tuple[np.ndarray, np.ndarray]:
    """Returns divided by the volatility of their day, and the volatilities (one more row, for tomorrow)."""
    v = np.column_stack([garch.variances(r[:, i], g) for i, g in enumerate(assets)])
    s = np.sqrt(v)
    return r / s[:-1], s


def scenarios(r: np.ndarray, f: Fitted) -> np.ndarray:
    """Tomorrow, once per past day: the shocks of that day, freed from the correlations of that day, given those of today."""
    z, s = shocks(r, f.assets)
    c = np.linalg.cholesky(dependence.path(z, *f.ties))
    free = np.linalg.solve(c[:-1], z[:, :, None])[:, :, 0]
    return free @ c[-1].T * s[-1]


_draws: dict[tuple[int, int], tuple[np.ndarray, np.ndarray]] = {}


def simulate(r: np.ndarray, f: Fitted, n: int = DRAWS) -> np.ndarray:
    """Draws from a Student-t copula with a Student-t law for each position. The same random numbers every day, so days can be compared."""
    k = r.shape[1]
    if (n, k) not in _draws:
        g = np.random.default_rng(20261226)
        _draws[n, k] = g.standard_normal((n // 2, k)), g.uniform(size=n // 2)
    e, u = _draws[n, k]
    z, s = shocks(r, f.assets)
    c = np.linalg.cholesky(dependence.path(z, *f.ties)[-1])
    x = e @ c.T / np.sqrt(stats.chi2.ppf(u, f.nu) / f.nu)[:, None]
    x = np.concatenate([x, -x])
    grid = np.linspace(-14, 14, 561)
    p = stats.t.cdf(grid, f.nu)
    out = np.empty_like(x)
    for i, g in enumerate(f.assets):
        nu = min(g.nu, 200.0)
        out[:, i] = np.interp(x[:, i], grid, stats.t.ppf(p, nu) * np.sqrt((nu - 2) / nu)) * s[-1, i]
    return out


def tonight(r: np.ndarray, w: np.ndarray, f: Fitted, use: set[str], levels: tuple[float, ...] = LEVELS) -> dict[str, dict]:
    """VaR and ES for tomorrow, method by method. `r` ends today."""
    p = r @ w
    out: dict[str, dict] = {}

    def put(name: str, sigma: float, law) -> None:
        out[name] = {"sigma": float(sigma)} | {q: law(q) for q in levels}

    if "history" in use:
        last = -p[-SHORT:]
        put("history", last.std(), lambda q: tails.empirical(last, q))
    if "normal" in use:
        k = 0.94 ** np.arange(len(r))[::-1]
        s = np.sqrt(np.sum(k * p**2) / k.sum())         # the same as w' S w with S the weighted covariance matrix
        put("normal", s, lambda q: tails.normal(s, q))
    if "garch_t" in use:
        s = np.sqrt(garch.variances(p, f.portfolio_t)[-1])
        put("garch_t", s, lambda q: tails.student(s, f.portfolio_t.nu, q))
    one = r.shape[1] == 1
    if use & {"filtered", "extreme"} or ("mawja" in use and one):
        s = np.sqrt(garch.variances(p, f.portfolio_n))
        z = -p / s[:-1]
        put("filtered", s[-1], lambda q: tuple(s[-1] * v for v in tails.empirical(z, q)))
        put("extreme", s[-1], lambda q: tuple(s[-1] * v for v in tails.extreme(z, q)))
        if one:
            out["mawja"] = out["extreme"]
    if "simulated" in use and not one:
        x = -(simulate(r, f) @ w)
        put("simulated", x.std(), lambda q: tails.empirical(x, q))
    if use & {"scenarios", "mawja"} and not one:
        y = -(scenarios(r, f) @ w)
        put("scenarios", y.std(), lambda q: tails.empirical(y, q))
        put("mawja", y.std(), lambda q: tails.extreme(y, q))
    return {m: out[m] for m in out if m in use}


def replay(returns: pd.DataFrame, w: pd.Series, first: str, last: str, use: list[str] | None = None, every: int = 5) -> pd.DataFrame:
    """One forecast per day between two dates, each made with the returns of the days before. Parameters are estimated again every `every` days."""
    use_ = set(use or METHODS)
    r, w_ = returns.to_numpy(float), w.reindex(returns.columns).to_numpy(float)
    days = returns.index
    at = np.flatnonzero((days >= first) & (days <= last))
    rows = []
    fitted = None
    for i, t in enumerate(at):
        if t < LEAST:
            continue
        if fitted is None or i % every == 0:
            low = max(0, t - WINDOW)
            fitted = estimate(r[low:t], w_, use_)
            fitted.first = low
        for name, x in tonight(r[fitted.first:t], w_, fitted, use_).items():
            rows.append((days[t], name, -float(r[t] @ w_), x["sigma"], *x[0.99], *x[0.975]))
    return pd.DataFrame(rows, columns=["day", "method", "loss", "sigma", "var99", "es99", "var975", "es975"])
