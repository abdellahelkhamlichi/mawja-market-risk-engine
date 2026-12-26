"""Weights that keep the worst days small (Rockafellar and Uryasev 2000), as a linear programme.

    least_risk      the smallest ES within the limits on each position and on what is traded
    stay_close      the portfolio nearest to the one that was chosen, with ES under a ceiling
"""

from __future__ import annotations

import numpy as np
from scipy.optimize import linprog
from scipy.sparse import csr_matrix, eye, hstack, vstack

from mawja.models import tails


def expected_shortfall(moves: np.ndarray, w: np.ndarray, level: float = 0.975) -> float:
    return tails.empirical(-(moves @ w), level)[1]


def _programme(moves, held, target, level, low, high, trade, ceiling):
    """Unknowns: weights, distance to `target`, what is traded, VaR, excess of each scenario."""
    t, n = moves.shape
    zero, one = csr_matrix((n, n)), eye(n)
    risk = np.concatenate([np.zeros(3 * n), [1.0], np.full(t, 1 / (t * (1 - level)))])
    col = np.zeros((n, 1))
    none = csr_matrix((n, t))
    a = [hstack([csr_matrix(-moves), csr_matrix((t, 2 * n)), csr_matrix(-np.ones((t, 1))), -eye(t)]),        # loss - VaR <= excess
         hstack([one, -one, zero, col, none]), hstack([-one, -one, zero, col, none]),                         # distance to the target
         hstack([one, zero, -one, col, none]), hstack([-one, zero, -one, col, none]),                         # what is traded
         csr_matrix(np.concatenate([np.zeros(2 * n), np.ones(n), np.zeros(1 + t)]))]
    b = [np.zeros(t), target, -target, held, -held, [2 * trade]]
    cost = risk
    if ceiling is not None:
        a.append(csr_matrix(risk))
        b.append([ceiling])
        cost = np.concatenate([np.zeros(n), np.ones(n), np.full(n, 1e-3), np.zeros(1 + t)])
    bounds = [(low, high)] * n + [(0, None)] * (2 * n) + [(None, None)] + [(0, None)] * t
    full = csr_matrix(np.concatenate([np.ones(n), np.zeros(2 * n + 1 + t)]))
    return linprog(cost, A_ub=vstack(a).tocsr(), b_ub=np.concatenate(b), A_eq=full, b_eq=[1.0], bounds=bounds, method="highs")


def least_risk(moves: np.ndarray, held: np.ndarray, level: float = 0.975, low: float = 0.0, high: float = 0.3, trade: float = 1.0) -> np.ndarray:
    """`trade` is the largest share of the portfolio that may change hands."""
    x = _programme(moves, held, held, level, low, high, trade, None)
    if x.status == 2 and trade < 1:              # the limits cannot be reached with so little trading: trade more
        return least_risk(moves, held, level, low, high, 1.0)
    return _clean(x.x[:len(held)])


def stay_close(moves: np.ndarray, held: np.ndarray, target: np.ndarray, ceiling: float, level: float = 0.975, low: float = 0.0, high: float = 1.0,
               trade: float = 1.0) -> tuple[np.ndarray, bool]:
    """The weights, and whether the ceiling could be respected. If it cannot, the least risky weights are given."""
    x = _programme(moves, held, target, level, low, high, trade, ceiling)
    if x.status != 0:
        return least_risk(moves, held, level, low, high, trade), False
    return _clean(x.x[:len(held)]), True


def _clean(w: np.ndarray) -> np.ndarray:
    w = np.where(np.abs(w) < 1e-9, 0, w)
    return w / w.sum()


def contributions(moves: np.ndarray, w: np.ndarray, level: float = 0.975) -> np.ndarray:
    """What each position brings to the ES: its average loss on the days that make the ES. They add up to it exactly."""
    loss = -(moves @ w)
    order = np.argsort(loss)[::-1]
    k = (1 - level) * len(loss)
    n = int(np.floor(k + 1e-9))
    part = np.zeros(len(loss))
    part[order[:n]] = 1
    if n < len(loss):
        part[order[n]] = k - n
    return -(part @ moves) / k * w
