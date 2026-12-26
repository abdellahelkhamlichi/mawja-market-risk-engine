"""Volatility that moves: GARCH(1,1) with, if asked, a stronger reaction to falls (GJR) and fat tails (Student-t).

    variance tomorrow = omega + (alpha + gamma if today is a fall) * today squared + beta * variance today

A share that did not move brings no news: its variance stays where it is until it moves again. This is used for positions that stand still often.

Written with numba so that thousands of fits on past data only take seconds. The mean is taken as zero, as usual at one day.
The tests compare the fits with the `arch` package.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import lgamma

import numpy as np
from numba import njit


@dataclass(frozen=True)
class Garch:
    omega: float
    alpha: float
    gamma: float
    beta: float
    nu: float            # degrees of freedom; infinite for a normal law
    start: float         # variance on the first day
    loglik: float

    @property
    def persistence(self) -> float:
        return self.alpha + self.gamma / 2 + self.beta


@njit(cache=True)
def _filter(r, idle, omega, alpha, gamma, beta, start):
    n = len(r)
    v = np.empty(n + 1)
    v[0] = start
    for t in range(n):
        e = r[t] * r[t]
        v[t + 1] = v[t] if idle[t] else omega + (alpha + (gamma if r[t] < 0 else 0.0)) * e + beta * v[t]
    return v


@njit(cache=True)
def _sig(x):
    return 1.0 / (1.0 + np.exp(-x))


@njit(cache=True)
def _unpack(x, s2, leverage, student):
    p = 0.9995 * _sig(x[0])                      # persistence
    news = p * _sig(x[1])                        # share that comes from today
    k = 3
    d = 0.0
    if leverage:
        d = _sig(x[k])
        k += 1
    nu = 2.05 + np.exp(x[k]) if student else np.inf
    return s2 * np.exp(x[2]) * (1 - p), news * (1 - d), 2 * news * d, p - news, nu


@njit(cache=True)
def _nll(x, r, idle, s2, start, leverage, student):
    for i in range(len(x)):
        if abs(x[i]) > 30:
            return 1e12
    if abs(x[2]) > 1.5:                          # long-run variance within a factor of 4.5 of the sample's
        return 1e12
    omega, alpha, gamma, beta, nu = _unpack(x, s2, leverage, student)
    if student and nu > 200:
        return 1e12
    v = start
    out = 0.0
    if student:
        c = lgamma((nu + 1) / 2) - lgamma(nu / 2) - 0.5 * np.log(np.pi * (nu - 2))
        for t in range(len(r)):
            if idle[t]:
                continue
            e = r[t] * r[t]
            out -= c - 0.5 * np.log(v) - (nu + 1) / 2 * np.log(1 + e / (v * (nu - 2)))
            v = omega + (alpha + (gamma if r[t] < 0 else 0.0)) * e + beta * v
    else:
        for t in range(len(r)):
            if idle[t]:
                continue
            e = r[t] * r[t]
            out += 0.5 * (np.log(2 * np.pi) + np.log(v) + e / v)
            v = omega + (alpha + (gamma if r[t] < 0 else 0.0)) * e + beta * v
    return out


@njit(cache=True)
def _simplex(x0, r, idle, s2, start, leverage, student, step, rounds):
    """Nelder-Mead."""
    n = len(x0)
    pts = np.empty((n + 1, n))
    val = np.empty(n + 1)
    for i in range(n + 1):
        pts[i] = x0
        if i > 0:
            pts[i, i - 1] += step
        val[i] = _nll(pts[i], r, idle, s2, start, leverage, student)
    for _ in range(rounds):
        o = np.argsort(val)
        pts, val = pts[o].copy(), val[o].copy()
        if val[n] - val[0] < 1e-7 and np.max(np.abs(pts[n] - pts[0])) < 1e-3:
            break
        mid = np.zeros(n)
        for i in range(n):
            mid += pts[i] / n
        a = mid + (mid - pts[n])
        fa = _nll(a, r, idle, s2, start, leverage, student)
        if fa < val[0]:
            b = mid + 2 * (mid - pts[n])
            fb = _nll(b, r, idle, s2, start, leverage, student)
            if fb < fa:
                pts[n], val[n] = b, fb
            else:
                pts[n], val[n] = a, fa
        elif fa < val[n - 1]:
            pts[n], val[n] = a, fa
        else:
            b = mid + 0.5 * (a - mid) if fa < val[n] else mid + 0.5 * (pts[n] - mid)
            fb = _nll(b, r, idle, s2, start, leverage, student)
            if fb < min(fa, val[n]):
                pts[n], val[n] = b, fb
            else:
                for i in range(1, n + 1):
                    pts[i] = pts[0] + 0.5 * (pts[i] - pts[0])
                    val[i] = _nll(pts[i], r, idle, s2, start, leverage, student)
    i = np.argmin(val)
    return pts[i], val[i]


def backcast(r: np.ndarray) -> float:
    """Variance of the first days, recent days first: where the recursion starts."""
    head = r[:75] ** 2
    w = 0.94 ** np.arange(len(head))
    return float(max(np.sum(w * head) / w.sum(), 1e-12))


OFTEN = 0.05             # a position is "often idle" when it stood still on more than this share of the days


def idle_days(r: np.ndarray) -> np.ndarray:
    still = r == 0
    return still if still.mean() > OFTEN else np.zeros(len(r), bool)


def fit(r: np.ndarray, leverage: bool = True, student: bool = True) -> Garch:
    """Most likely parameters for the returns given."""
    r = np.ascontiguousarray(r, dtype=float)
    idle = idle_days(r)
    s2, start = float(max(np.mean(r[~idle] ** 2), 1e-12)) if not idle.all() else 1e-12, backcast(r[~idle]) if not idle.all() else 1e-12
    x = np.array([4.0, -2.5, 0.0] + [0.0] * leverage + [1.8] * student)
    for step in (0.5, 0.15):
        x, f = _simplex(x, r, idle, s2, start, leverage, student, step, 700)
    omega, alpha, gamma, beta, nu = _unpack(x, s2, leverage, student)
    return Garch(omega, alpha, gamma, beta, float(nu), start, -float(f))


def variances(r: np.ndarray, g: Garch) -> np.ndarray:
    """Variance forecast for each day, and one more for tomorrow (the last value)."""
    r = np.ascontiguousarray(r, dtype=float)
    return _filter(r, idle_days(r), g.omega, g.alpha, g.gamma, g.beta, g.start)
