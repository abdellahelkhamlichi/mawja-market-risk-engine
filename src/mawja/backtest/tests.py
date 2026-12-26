"""Was the forecast right? Each function takes the losses and the forecasts made the day before.

    count          Kupiec 1995: as many days beyond the VaR as promised
    order          Christoffersen 1998: those days do not come in bunches
    light          Basel committee: green, orange or red over 250 days
    shortfall      Acerbi and Szekely 2014, second test: beyond the VaR, losses as large as the ES says; law by simulation
    score          Fissler and Ziegel 2016: one number for the pair (VaR, ES), lower is better
    compare        Diebold and Mariano 1995: is a difference of score more than luck
    leaders        Hansen, Lunde and Nason 2011: the methods that cannot be told apart from the best one
"""

from __future__ import annotations

import numpy as np
from scipy import stats


def count(beyond: np.ndarray, level: float) -> dict:
    """Likelihood ratio on the number of days beyond the VaR, and the exact 95% interval of the share."""
    n, x, p = len(beyond), int(np.sum(beyond)), 1 - level
    share = x / n
    lr = 2 * ((x * np.log(share / p) if x else 0) + ((n - x) * np.log((1 - share) / (1 - p)) if x < n else 0))
    low = stats.beta.ppf(0.025, x, n - x + 1) if x else 0.0
    high = stats.beta.ppf(0.975, x + 1, n - x) if x < n else 1.0
    return {"days": n, "beyond": x, "expected": n * p, "share": share, "low": float(low), "high": float(high), "p": float(stats.chi2.sf(lr, 1))}


def order(beyond: np.ndarray) -> dict:
    """Does a day beyond the VaR make the next one more likely?"""
    b = np.asarray(beyond, bool)
    a, c = b[:-1], b[1:]
    n00, n01, n10, n11 = (int(np.sum(x & y)) for x, y in ((~a, ~c), (~a, c), (a, ~c), (a, c)))
    p0, p1, p = n01 / max(n00 + n01, 1), n11 / max(n10 + n11, 1), (n01 + n11) / len(c)

    def ll(q, yes, no):
        return (yes * np.log(q) if yes else 0) + (no * np.log(1 - q) if no else 0)

    lr = 2 * (ll(p0, n01, n00) + ll(p1, n11, n10) - ll(p, n01 + n11, n00 + n10))
    return {"after_calm": p0, "after_beyond": p1, "pairs": n11, "p": float(stats.chi2.sf(max(lr, 0), 1))}


def light(beyond: np.ndarray, days: int = 250) -> dict:
    """Share of the days spent in each colour, the count being made on the last 250 days."""
    k = np.convolve(np.asarray(beyond, int), np.ones(days, int), "valid")
    return {"green": float(np.mean(k <= 4)), "orange": float(np.mean((k > 4) & (k < 10))), "red": float(np.mean(k >= 10)), "worst": int(k.max())}


def multiplier(beyond_last_year: int) -> float:
    """Basel: capital is this number times the VaR."""
    return 3 + [0, 0, 0, 0, 0, 0.40, 0.50, 0.65, 0.75, 0.85][beyond_last_year] if beyond_last_year < 10 else 4.0


def shortfall(loss: np.ndarray, var: np.ndarray, es: np.ndarray, level: float, draws: int = 4000, seed: int = 7) -> dict:
    """Second test of Acerbi and Szekely. Zero when ES is right, positive when losses are worse than said.

    Under the hypothesis, losses beyond the VaR are drawn from a Student-t whose own ES / VaR ratio is the one announced on average, rescaled each day.
    """
    p = 1 - level
    z = float(np.sum(loss * (loss > var) / es) / (len(loss) * p) - 1)
    ratio = float(np.mean(es / var))
    grid = np.linspace(2.2, 60, 600)
    q = stats.t.ppf(level, grid)
    nu = float(grid[np.argmin(np.abs(stats.t.pdf(q, grid) / p * (grid + q * q) / (grid - 1) / q - ratio))])
    qv, g = stats.t.ppf(level, nu), np.random.default_rng(seed)
    ev = stats.t.pdf(qv, nu) / p * (nu + qv * qv) / (nu - 1)
    k = g.binomial(len(loss), p, size=draws)
    tail = stats.t.ppf(1 - p * g.uniform(size=int(k.sum())), nu) / ev
    at = np.repeat(np.arange(draws), k)
    law = np.bincount(at, tail, minlength=draws) / (len(loss) * p) - 1
    return {"z": z, "p": float((np.sum(law >= z) + 1) / (draws + 1))}


def score(loss: np.ndarray, var: np.ndarray, es: np.ndarray, level: float) -> np.ndarray:
    """Joint loss of VaR and ES, in the form that does not depend on the unit (Patton, Ziegel and Chen 2019)."""
    p = 1 - level
    return (loss > var) * (loss - var) / (p * es) + var / es + np.log(es) - 1


def pinball(loss: np.ndarray, var: np.ndarray, level: float) -> np.ndarray:
    d = loss - var
    return np.where(d > 0, level * d, (level - 1) * d)


def long_run(d: np.ndarray) -> float:
    """Variance of the mean of `d` when neighbours are linked (Newey and West)."""
    n = len(d)
    e = d - d.mean()
    lags = int(np.floor(4 * (n / 100) ** (2 / 9)))
    v = e @ e / n
    for k in range(1, lags + 1):
        v += 2 * (1 - k / (lags + 1)) * (e[k:] @ e[:-k]) / n
    return float(max(v, 1e-300) / n)


def compare(a: np.ndarray, b: np.ndarray) -> dict:
    """Mean of a - b. Negative: a is better."""
    d = np.asarray(a) - np.asarray(b)
    s = np.sqrt(long_run(d))
    return {"difference": float(d.mean()), "t": float(d.mean() / s), "p": float(2 * stats.norm.sf(abs(d.mean() / s)))}


def blocks(n: int, draws: int, length: int, seed: int) -> np.ndarray:
    """Rows of days drawn by blocks (stationary bootstrap would do as well); neighbours stay together."""
    g = np.random.default_rng(seed)
    k = int(np.ceil(n / length))
    return ((g.integers(0, n, size=(draws, k))[:, :, None] + np.arange(length)) % n).reshape(draws, -1)[:, :n]


def leaders(scores: dict[str, np.ndarray], alpha: float = 0.10, draws: int = 2000, length: int = 20, seed: int = 11) -> dict[str, float]:
    """Model confidence set: p-value of each method. Those above `alpha` stay in the set."""
    names = list(scores)
    x = np.column_stack([scores[k] for k in names])
    idx = blocks(len(x), draws, length, seed)
    boot = np.stack([x[:, j][idx].mean(1) for j in range(len(names))], 1)
    mean = x.mean(0)
    left, p, out = list(range(len(names))), 0.0, {}
    while len(left) > 1:
        d = mean[left] - mean[left].mean()
        b = boot[:, left] - boot[:, left].mean(1, keepdims=True) - d
        s = np.sqrt(np.mean(b**2, 0))
        t, law = d / s, np.max(b / s, 1)
        p = max(p, float(np.mean(law >= t.max())))
        gone = left[int(np.argmax(t))]
        out[names[gone]] = p
        left.remove(gone)
    out[names[left[0]]] = 1.0
    return {k: out[k] for k in names}
