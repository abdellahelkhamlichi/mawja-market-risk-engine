"""From a law of losses to two numbers: VaR, the loss passed one day in a hundred, and ES, the average loss of the worst days.

Losses are positive. `level` is 0.99 for "one day in a hundred".
"""

from __future__ import annotations

import numpy as np
from numba import njit
from scipy import stats


def empirical(losses: np.ndarray, level: float) -> tuple[float, float]:
    """Quantile and average beyond it, without any assumption. The last day enters the average in part, so that ES never jumps."""
    x = np.sort(losses)[::-1]
    k = (1 - level) * len(x)
    n = int(np.floor(k + 1e-9))
    var = x[min(n, len(x) - 1)]
    return float(var), float((x[:n].sum() + (k - n) * var) / k)


def normal(sigma: float, level: float) -> tuple[float, float]:
    z = stats.norm.ppf(level)
    return sigma * z, sigma * stats.norm.pdf(z) / (1 - level)


def student(sigma: float, nu: float, level: float) -> tuple[float, float]:
    """Student-t rescaled so that its standard deviation is `sigma`."""
    if not np.isfinite(nu) or nu > 200:
        return normal(sigma, level)
    q, k = stats.t.ppf(level, nu), np.sqrt((nu - 2) / nu)
    return sigma * k * q, sigma * k * stats.t.pdf(q, nu) / (1 - level) * (nu + q * q) / (nu - 1)


@njit(cache=True)
def _gpd_nll(xi, beta, y):
    if beta <= 0 or xi > 0.9 or xi < -0.5:
        return 1e12
    out = len(y) * np.log(beta)
    for v in y:
        a = 1 + xi * v / beta
        if a <= 0:
            return 1e12
        out += v / beta if abs(xi) < 1e-8 else (1 / xi + 1) * np.log(a)
    return out


@njit(cache=True)
def _gpd_fit(y):
    """Generalised Pareto: a search over the ratio xi / beta (Grimshaw), where the best xi is known in closed form."""
    top, mean = y.max(), y.mean()
    best, bx, bb = _gpd_nll(1e-9, mean, y), 0.0, mean
    lo, hi = -1 / top + 1e-6 / mean, 5 / mean
    for _ in range(3):
        grid = np.linspace(lo, hi, 60)
        at = 0
        value = np.inf
        for i, theta in enumerate(grid):
            if abs(theta) < 1e-9 / mean:
                continue
            xi = np.mean(np.log(1 + theta * y))
            f = _gpd_nll(xi, xi / theta, y)
            if f < value:
                value, at = f, i
                if f < best:
                    best, bx, bb = f, xi, xi / theta
        width = (hi - lo) / 59
        lo, hi = max(-1 / top + 1e-6 / mean, grid[at] - width), grid[at] + width
    return bx, bb


def extreme(losses: np.ndarray, level: float, share: float = 0.10) -> tuple[float, float]:
    """Extreme value theory: the worst `share` of the losses follow a generalised Pareto law, which goes further than the worst loss seen."""
    x = np.sort(losses)[::-1]
    k = max(int(share * len(x)), 20)
    u = x[k]
    xi, beta = _gpd_fit(x[:k] - u)
    ratio = len(x) * (1 - level) / k
    var = u + (beta / xi * (ratio**-xi - 1) if abs(xi) > 1e-6 else -beta * np.log(ratio))
    xi = min(xi, 0.7)
    return float(var), float(var + (beta + xi * (var - u)) / (1 - xi))
