"""What if? Three ways to ask.

    replay      the days of a past crisis, on the portfolio held today
    spread      one or a few positions fall by an amount you choose; the others follow as they usually do with them
    reverse     which move, among all those that cost L, is the least surprising
"""

from __future__ import annotations

import numpy as np
import pandas as pd

CRISES = {
    "2008": ("2008-09-12", "2008-11-20", "Fall of Lehman Brothers"),
    "2020": ("2020-02-19", "2020-03-23", "Start of the pandemic"),
    "2022": ("2022-01-03", "2022-10-14", "Interest rates go up"),
    "2025": ("2025-04-02", "2025-04-08", "Customs duties"),
}


def replay(returns: pd.DataFrame, w: pd.Series, first: str, last: str) -> pd.Series:
    """Gain of each position, in share of the portfolio, if nothing is sold between the evening of `first` and the evening of `last`."""
    r = returns.loc[(returns.index > first) & (returns.index <= last)]
    return ((1 + r).prod() - 1) * w


def worst(returns: pd.DataFrame, w: pd.Series, days: int = 20, how_many: int = 5) -> pd.DataFrame:
    """The worst stretches of `days` days, without overlap."""
    path = np.log1p(returns @ w).cumsum()
    move = np.expm1(path - path.shift(days)).dropna()
    out = []
    while len(out) < how_many and len(move):
        end = move.idxmin()
        at = returns.index.get_loc(end)
        out.append({"first": returns.index[at - days], "last": end, "gain": float(move[end])})
        near = returns.index[max(0, at - days):at + days + 1]
        move = move.drop(near, errors="ignore")
    return pd.DataFrame(out)


def covariance_of_bad_days(returns: pd.DataFrame, driver: str, share: float = 0.10) -> pd.DataFrame:
    """How positions move together on the days when `driver` falls most. Second moments around zero: the falls themselves are the subject."""
    r = returns.loc[returns[driver] <= returns[driver].quantile(share)]
    return r.T @ r / len(r)


def spread(shock: dict[str, float], cov: pd.DataFrame) -> pd.Series:
    """Most likely move of every position when some of them are known: S21 S11^-1 x."""
    known = list(shock)
    x = pd.Series(shock, dtype=float)
    move = cov[known] @ np.linalg.solve(cov.loc[known, known], x)
    move[known] = x
    return move


def doubt(known: list[str], cov: pd.DataFrame, w: pd.Series, days: int) -> float:
    """Standard deviation, over `days` days, of what the known positions do not say about the portfolio.

    `cov` is the one of the bad days, like the guess itself: on calm days, the rest moves less than it does when it matters.
    """
    rest = [c for c in cov.columns if c not in known]
    a, b, c = cov.loc[rest, rest].to_numpy(), cov.loc[rest, known].to_numpy(), cov.loc[known, known].to_numpy()
    left, x = a - b @ np.linalg.solve(c, b.T), w.reindex(rest).to_numpy()
    return float(np.sqrt(max(x @ left @ x, 0) * days))


def together(shock: dict[str, float], cov: pd.DataFrame, signs: pd.Series) -> pd.Series:
    """Correlations all pushed to one, for or against: every position moves by the same number of its own volatilities."""
    s = np.sqrt(np.diag(cov))
    s = pd.Series(s, cov.index)
    size = np.mean([abs(v) / s[k] for k, v in shock.items()])
    move = -size * s * signs
    move[list(shock)] = pd.Series(shock, dtype=float)
    return move


def reverse(cov: pd.DataFrame, w: pd.Series, loss: float, days: int = 20) -> dict:
    """The least surprising move over `days` days that costs `loss`, when each day looks like tomorrow.

    For a law shaped like an ellipse, the move is in the direction S w: positions that carry the risk move most.
    `volatilities` says how far it is: 1 is an ordinary move of the portfolio over that time.
    """
    c = cov.to_numpy() * days
    x = w.reindex(cov.index).to_numpy()
    var = float(x @ c @ x)
    return {"move": pd.Series(-loss * (c @ x) / var, cov.index), "volatilities": float(loss / np.sqrt(var))}


def seen(returns: pd.DataFrame, w: pd.Series, loss: float, days: int = 20) -> list[str]:
    """Evenings after which the portfolio lost at least `loss` in `days` days, without overlap."""
    w_ = worst(returns, w, days, max(3, len(returns) // days))
    return sorted(str(d.date()) for d in w_.loc[w_["gain"] <= -loss, "first"]) if len(w_) else []
