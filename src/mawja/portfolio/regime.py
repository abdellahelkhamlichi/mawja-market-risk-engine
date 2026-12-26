"""Calm sea or rough sea? A hidden Markov model with two or three states, fitted by Baum and Welch's algorithm.

Two answers can be read from the same model, and confusing them is a classic mistake:

    known     probability of each state with the data of the day and before: this is what a person could know
    hindsight probability with the whole history, the days after included: it sees the storm coming, because it has read the end
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from numba import njit


@dataclass(frozen=True)
class States:
    move: np.ndarray        # move[i, j]: chance of going from i to j
    mean: np.ndarray
    sigma: np.ndarray       # from the calmest to the roughest
    first: np.ndarray
    loglik: float

    @property
    def parameters(self) -> int:
        k = len(self.mean)
        return k * (k - 1) + 2 * k + (k - 1)


@njit(cache=True)
def _density(x, mean, sigma):
    out = np.empty((len(x), len(mean)))
    for t in range(len(x)):
        for j in range(len(mean)):
            z = (x[t] - mean[j]) / sigma[j]
            out[t, j] = np.exp(-0.5 * z * z) / sigma[j] / 2.5066282746310002 + 1e-300
    return out


@njit(cache=True)
def _forward(d, move, first):
    n, k = d.shape
    a, c = np.empty((n, k)), np.empty(n)
    for t in range(n):
        for j in range(k):
            s = first[j]
            if t > 0:
                s = 0.0
                for i in range(k):
                    s += a[t - 1, i] * move[i, j]
            a[t, j] = s * d[t, j]
        c[t] = a[t].sum()
        a[t] /= c[t]
    return a, c


@njit(cache=True)
def _backward(d, move, c):
    n, k = d.shape
    b = np.ones((n, k))
    for t in range(n - 2, -1, -1):
        for i in range(k):
            s = 0.0
            for j in range(k):
                s += move[i, j] * d[t + 1, j] * b[t + 1, j]
            b[t, i] = s / c[t + 1]
    return b


@njit(cache=True)
def _learn(x, move, mean, sigma, first, rounds):
    k, n, old, ll = len(mean), len(x), -np.inf, -np.inf
    floor = 0.05 * np.std(x)
    for _ in range(rounds):
        d = _density(x, mean, sigma)
        a, c = _forward(d, move, first)
        b = _backward(d, move, c)
        ll = np.log(c).sum()
        g = a * b
        new = np.zeros((k, k))
        for t in range(n - 1):
            for i in range(k):
                for j in range(k):
                    new[i, j] += a[t, i] * move[i, j] * d[t + 1, j] * b[t + 1, j] / c[t + 1]
        for i in range(k):
            move[i] = new[i] / new[i].sum()
            w = g[:, i].sum()
            mean[i] = (g[:, i] * x).sum() / w
            sigma[i] = max(np.sqrt((g[:, i] * (x - mean[i]) ** 2).sum() / w), floor)
        first = g[0] / g[0].sum()
        if ll - old < 1e-6 * n / 1000:
            break
        old = ll
    return move, mean, sigma, first, ll


def fit(x: np.ndarray, k: int = 2) -> States:
    x = np.ascontiguousarray(x, dtype=float)
    best = None
    for spread in (1.5, 3.0):
        stay = np.full((k, k), 0.03 / (k - 1))
        np.fill_diagonal(stay, 0.97)
        scale = np.geomspace(1 / spread, spread, k) * x.std()
        out = _learn(x, stay, np.full(k, x.mean()), scale, np.full(k, 1 / k), 500)
        if best is None or out[4] > best[4]:
            best = out
    o = np.argsort(best[2])
    return States(best[0][np.ix_(o, o)], best[1][o], best[2][o], best[3][o], float(best[4]))


def bic(s: States, n: int) -> float:
    return s.parameters * np.log(n) - 2 * s.loglik


def known(x: np.ndarray, s: States) -> np.ndarray:
    return _forward(_density(np.ascontiguousarray(x, float), s.mean, s.sigma), s.move, s.first)[0]


def hindsight(x: np.ndarray, s: States) -> np.ndarray:
    d = _density(np.ascontiguousarray(x, float), s.mean, s.sigma)
    a, c = _forward(d, s.move, s.first)
    g = a * _backward(d, s.move, c)
    return g / g.sum(1, keepdims=True)


def follow(x: pd.Series, first: str, last: str, k: int = 2, every: int = 21, least: int = 250) -> pd.DataFrame:
    """For each evening, chance that tomorrow is a rough day: the model is learned on the past, again every month, and never sees what follows."""
    v, out, s = x.to_numpy(float), [], None
    at = [t for t in np.flatnonzero((x.index >= first) & (x.index <= last)) if t + 1 >= least]
    for i, t in enumerate(at):
        if s is None or i % every == 0:
            s = fit(v[:t + 1], k)
        p = known(v[:t + 1], s)[-1]
        tomorrow = p @ s.move
        out.append((x.index[t], p[-1], tomorrow[-1], np.sqrt(tomorrow @ (s.sigma**2 + s.mean**2) - (tomorrow @ s.mean) ** 2)))
    return pd.DataFrame(out, columns=["day", "rough", "rough_tomorrow", "sigma"]).set_index("day")
