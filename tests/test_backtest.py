import numpy as np
import pytest
from scipy import stats

from mawja.backtest import tests


def test_count_against_a_known_value():
    b = np.zeros(1000, bool)
    b[:19] = True                                # 19 days instead of 10
    lr = -2 * (stats.binom.logpmf(19, 1000, 0.01) - stats.binom.logpmf(19, 1000, 0.019))
    got = tests.count(b, 0.99)
    assert got["p"] == pytest.approx(stats.chi2.sf(lr, 1), rel=1e-9)
    assert got["low"] < 0.019 < got["high"]
    assert tests.count(np.zeros(250, bool), 0.99)["p"] == pytest.approx(stats.chi2.sf(-500 * np.log(0.99), 1))


def test_order_sees_days_that_come_together():
    b = np.zeros(2000, bool)
    b[::100] = True
    assert tests.order(b)["p"] > 0.3
    b[:] = False
    for i in range(0, 2000, 400):
        b[i:i + 4] = True
    assert tests.order(b)["p"] < 1e-6


def test_light_of_basel():
    b = np.zeros(500, bool)
    assert tests.light(b)["green"] == 1
    b[100:110] = True
    x = tests.light(b)
    assert x["worst"] == 10 and x["red"] > 0
    assert [tests.multiplier(k) for k in (0, 4, 5, 9, 10, 30)] == [3, 3, 3.4, 3.85, 4, 4]


def test_shortfall_accepts_the_truth_and_refuses_a_low_wall():
    z = np.random.default_rng(4).standard_t(5, 3000)
    q = stats.t.ppf(0.975, 5)
    es = stats.t.pdf(q, 5) / 0.025 * (5 + q * q) / 4
    one = np.ones(3000)
    assert tests.shortfall(z, q * one, es * one, 0.975)["p"] > 0.05
    assert tests.shortfall(z, 0.8 * q * one, 0.8 * es * one, 0.975)["p"] < 0.01


def test_score_is_smallest_for_the_truth():
    z = np.random.default_rng(5).standard_normal(200_000)
    v, e = stats.norm.ppf(0.975), stats.norm.pdf(stats.norm.ppf(0.975)) / 0.025
    best = tests.score(z, v, e, 0.975).mean()
    for a, b in ((0.85, 1), (1.15, 1), (1, 0.9), (1, 1.15), (0.9, 0.9), (1.1, 1.1)):
        assert tests.score(z, a * v, max(b * e, a * v), 0.975).mean() > best


def test_leaders_drops_the_bad_one_and_keeps_the_equals():
    g = np.random.default_rng(6)
    x = g.normal(size=2000)
    s = {"a": x + g.normal(0, 0.1, 2000), "b": x + g.normal(0, 0.1, 2000), "bad": x + 0.2 + g.normal(0, 0.1, 2000)}
    p = tests.leaders(s, draws=500)
    assert p["bad"] < 0.05 and max(p["a"], p["b"]) == 1
    assert tests.compare(s["a"], s["bad"])["t"] < -10


def test_long_run_variance_of_linked_days():
    g = np.random.default_rng(7)
    e = g.normal(size=50_000)
    x = np.convolve(e, np.ones(5) / 5, "valid")
    assert tests.long_run(x) * len(x) == pytest.approx(1, rel=0.12)
