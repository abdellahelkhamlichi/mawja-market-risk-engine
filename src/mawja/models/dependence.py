"""How the positions move together, day after day (dynamic conditional correlation, Engle 2002).

    Q tomorrow = (1 - a - b) * average + a * today's shocks + b * Q today,   then rescaled into a correlation matrix
"""

from __future__ import annotations

import numpy as np
from numba import njit


@njit(cache=True)
def _path(z, s, a, b):
    """Correlation matrix of every day, and of tomorrow at the end."""
    t, n = z.shape
    out = np.empty((t + 1, n, n))
    q = s.copy()
    for i in range(t + 1):
        for j in range(n):
            for k in range(n):
                out[i, j, k] = q[j, k] / np.sqrt(q[j, j] * q[k, k])
        if i < t:
            for j in range(n):
                for k in range(n):
                    q[j, k] = (1 - a - b) * s[j, k] + a * z[i, j] * z[i, k] + b * q[j, k]
    return out


@njit(cache=True)
def _nll(z, s, a, b):
    t, n = z.shape
    q = s.copy()
    c = np.empty((n, n))
    y = np.empty(n)
    out = 0.0
    for i in range(t):
        for j in range(n):
            for k in range(j + 1):
                c[j, k] = q[j, k] / np.sqrt(q[j, j] * q[k, k])
        for j in range(n):                       # Cholesky in place, and the solution of L y = z on the way
            for k in range(j + 1):
                v = c[j, k]
                for m in range(k):
                    v -= c[j, m] * c[k, m]
                c[j, k] = np.sqrt(max(v, 1e-10)) if j == k else v / c[k, k]
            v = z[i, j]
            for m in range(j):
                v -= c[j, m] * y[m]
            y[j] = v / c[j, j]
            out += np.log(c[j, j]) + 0.5 * y[j] * y[j]
        for j in range(n):
            for k in range(n):
                q[j, k] = (1 - a - b) * s[j, k] + a * z[i, j] * z[i, k] + b * q[j, k]
    return out


def fit(z: np.ndarray) -> tuple[np.ndarray, float, float]:
    """Average matrix, a and b, from shocks already divided by their volatility. A coarse grid, then a finer one around the best point."""
    s = np.corrcoef(z, rowvar=False)
    s = 0.98 * s + 0.02 * np.eye(len(s))
    best = (np.inf, 0.02, 0.95)
    for a in (0.005, 0.015, 0.03, 0.05):
        for p in (0.90, 0.96, 0.985, 0.995):
            f = _nll(z, s, a, p - a)
            best = min(best, (f, a, p - a))
    _, a0, b0 = best
    for da in (-0.006, 0, 0.006):
        for p in (a0 + b0 - 0.012, a0 + b0, min(a0 + b0 + 0.006, 0.998)):
            a = max(a0 + da, 0.001)
            best = min(best, (_nll(z, s, a, p - a), a, p - a))
    return s, best[1], best[2]


def path(z: np.ndarray, s: np.ndarray, a: float, b: float) -> np.ndarray:
    return _path(np.ascontiguousarray(z), s, a, b)
