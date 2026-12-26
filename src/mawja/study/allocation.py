"""Does watching the worst days pay? Four ways to run the same nine funds, month after month, costs included.

    chosen        the mix of configs/mawja.yaml, put back in place every month
    equal         one ninth each
    least_risk    the smallest ES, between 2% and 30% per position
    under_limit   the chosen mix, moved as little as possible when its ES passes the ceiling
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from mawja import data
from mawja.backtest import tests
from mawja.config import settings
from mawja.models import methods, tails
from mawja.portfolio import allocate

NAMES = ["chosen", "equal", "least_risk", "under_limit"]
MONTH = 21


def _decide(name: str, moves: np.ndarray, before: np.ndarray | None, chosen: np.ndarray, rule: dict) -> np.ndarray:
    """Weights for the month to come. The first month, there is no limit on what is traded."""
    equal = np.full(len(chosen), 1 / len(chosen))
    if name in ("chosen", "equal"):
        return chosen if name == "chosen" else equal
    old, trade = (chosen, 1.0) if before is None else (before, rule["trade"])
    if name == "least_risk":
        return allocate.least_risk(moves, old, 0.975, rule["low"], rule["high"], trade)
    return allocate.stay_close(moves, old, chosen, rule["ceiling"], 0.975, rule["low"], rule["high"], trade)[0]


def run(first: str, last: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Daily results after costs, with the VaR announced the day before; and the weights chosen each month."""
    rule = settings()["allocation"]
    r, chosen = data.returns("world"), data.weights("world").to_numpy()
    x = r.to_numpy(float)
    held = {k: None for k in NAMES}
    days, orders = [], []
    at = np.flatnonzero((r.index >= first) & (r.index <= last))
    for i, t in enumerate(at):
        if i % 5 == 0:
            low = max(0, t - methods.WINDOW)
            f = methods.estimate(x[low:t], chosen, {"mawja"})
        moves = methods.scenarios(x[low:t], f)
        row: dict = {"day": r.index[t]}
        for k in NAMES:
            before = held[k]
            cost = 0.0
            if i % MONTH == 0:
                new = _decide(k, moves, before, chosen, rule)
                moved = 0.0 if before is None else float(np.abs(new - before).sum())
                cost = moved * rule["cost"]
                held[k] = new
                orders.append({"day": r.index[t], "name": k, "traded": moved / 2, "es": allocate.expected_shortfall(moves, new)} |
                              dict(zip(r.columns, new, strict=True)))
            w = held[k]
            law = -(moves @ w)
            var99 = tails.extreme(law, 0.99)[0]
            var975, es975 = tails.extreme(law, 0.975)
            gain = float(x[t] @ w) - cost
            row |= {k: gain, f"{k}_var99": var99, f"{k}_var975": var975, f"{k}_es975": es975}
            held[k] = w * (1 + x[t]) / (1 + float(x[t] @ w))
        days.append(row)
    return pd.DataFrame(days).set_index("day"), pd.DataFrame(orders)


def figures(g: np.ndarray) -> dict:
    path = np.cumprod(1 + g)
    top = np.maximum.accumulate(np.concatenate([[1.0], path]))[1:]
    return {"gain": float(path[-1] ** (252 / len(g)) - 1), "volatility": float(g.std() * 252**0.5), "ratio": float(g.mean() / g.std() * 252**0.5),
            "es975": tails.empirical(-g, 0.975)[1], "deepest": float((1 - path / top).max())}


def summary(d: pd.DataFrame, orders: pd.DataFrame, draws: int = 4000) -> dict:
    rows = []
    for k in NAMES:
        g = d[k].to_numpy()
        beyond = g < -d[f"{k}_var99"].to_numpy()
        rows.append({"name": k} | figures(g) | {"traded_per_year": float(orders.loc[orders["name"] == k, "traded"].sum() * 252 / len(d)),
                                                "beyond": tests.count(beyond, 0.99)})
    idx = tests.blocks(len(d), draws, 60, 5)
    against = []
    for k in NAMES[1:]:
        a, b = d[k].to_numpy()[idx], d["chosen"].to_numpy()[idx]
        ratio = (a.mean(1) / a.std(1) - b.mean(1) / b.std(1)) * 252**0.5
        m = int(0.025 * len(d))
        worst = np.sort(-a, 1)[:, -m:].mean(1) / np.sort(-b, 1)[:, -m:].mean(1) - 1
        against.append({"name": k, "ratio_low": float(np.quantile(ratio, 0.025)), "ratio_high": float(np.quantile(ratio, 0.975)),
                        "es_low": float(np.quantile(worst, 0.025)), "es_high": float(np.quantile(worst, 0.975))})
    return {"rows": rows, "against_chosen": against}
