import numpy as np
import pandas as pd
import pytest

NAMES = ["SHARES", "BONDS", "GOLD"]


@pytest.fixture(scope="session")
def market() -> pd.DataFrame:
    """Three invented positions: moving volatility, fat tails, shares and bonds against each other."""
    g = np.random.default_rng(3)
    c = np.linalg.cholesky(np.array([[1, -0.4, 0.1], [-0.4, 1, 0.2], [0.1, 0.2, 1]]))
    t = 1400
    z = g.standard_normal((t, 3)) @ c.T / np.sqrt(g.chisquare(6, t) / 6)[:, None] * np.sqrt(4 / 6)
    r, v = np.empty((t, 3)), np.array([1e-4, 3e-5, 8e-5])
    base = v.copy()
    for i in range(t):
        r[i] = np.sqrt(v) * z[i]
        v = 0.02 * base + 0.08 * r[i] ** 2 + 0.90 * v
    return pd.DataFrame(r, columns=NAMES, index=pd.bdate_range("2015-01-01", periods=t))


@pytest.fixture(scope="session")
def mix() -> pd.Series:
    return pd.Series({"SHARES": 0.5, "BONDS": 0.3, "GOLD": 0.2})
