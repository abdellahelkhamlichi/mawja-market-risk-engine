import numpy as np
import pandas as pd
import pytest

from mawja.models import methods, tails
from mawja.portfolio import allocate, regime
from mawja.stress import scenarios as S
from mawja.volatility import har


def test_replay_of_a_crisis(market, mix):
    a, b = market.index[100], market.index[120]
    gain = S.replay(market, mix, str(a.date()), str(b.date()))
    path = (1 + market.iloc[101:121]).prod() - 1
    assert gain.sum() == pytest.approx(float(path @ mix))


def test_worst_stretches_do_not_overlap(market, mix):
    w = S.worst(market, mix, 20, 4)
    assert (w["gain"].diff().dropna() >= 0).all()
    at = [market.index.get_loc(d) for d in w["last"]]
    assert min(abs(i - j) for i in at for j in at if i != j) > 20


def test_spread_is_a_regression(market):
    cov = market.T @ market / len(market)
    move = S.spread({"SHARES": -0.10}, cov)
    beta = float(market["SHARES"] @ market["BONDS"] / (market["SHARES"] @ market["SHARES"]))
    assert move["SHARES"] == -0.10
    assert move["BONDS"] == pytest.approx(-0.10 * beta)
    assert move["BONDS"] > 0


def test_reverse_costs_the_loss_and_nothing_is_more_likely(market, mix):
    cov = market.cov()
    x = S.reverse(cov, mix, 0.2)
    move = x["move"].to_numpy()
    assert -(move @ mix) == pytest.approx(0.2)
    inv = np.linalg.inv(cov.to_numpy() * 20)
    size = move @ inv @ move
    assert np.sqrt(size) == pytest.approx(x["volatilities"])
    assert len(S.seen(market, mix, 0.05)) >= len(S.seen(market, mix, 0.08))
    g = np.random.default_rng(1)
    for _ in range(200):                                       # other moves with the same loss are further away
        y = move + g.normal(0, 0.05, 3)
        y *= -0.2 / (y @ mix)
        assert y @ inv @ y >= size - 1e-9


@pytest.fixture(scope="module")
def moves(market, mix):
    r = market.to_numpy()
    return methods.scenarios(r, methods.estimate(r, mix.to_numpy(), {"mawja"}))


def test_least_risk_is_the_least(moves):
    w = allocate.least_risk(moves, np.full(3, 1 / 3), low=0, high=1)
    best = allocate.expected_shortfall(moves, w)
    g = np.random.default_rng(2)
    assert w.sum() == pytest.approx(1)
    assert all(allocate.expected_shortfall(moves, v) >= best - 1e-9 for v in g.dirichlet(np.ones(3), 2000))


def test_stay_close_moves_as_little_as_needed(moves, mix):
    chosen = mix.to_numpy()
    now = allocate.expected_shortfall(moves, chosen)
    same, ok = allocate.stay_close(moves, chosen, chosen, 1.1 * now)
    assert ok and np.allclose(same, chosen, atol=1e-6)
    least = allocate.expected_shortfall(moves, allocate.least_risk(moves, chosen, low=0, high=1))
    middle = (now + least) / 2
    w, ok = allocate.stay_close(moves, chosen, chosen, middle)
    assert ok and allocate.expected_shortfall(moves, w) == pytest.approx(middle, rel=1e-6)
    _, ok = allocate.stay_close(moves, chosen, chosen, 0.5 * least)
    assert not ok


def test_trading_limit(moves):
    held = np.array([1.0, 0, 0])
    w = allocate.least_risk(moves, held, low=0, high=1, trade=0.2)
    assert np.abs(w - held).sum() <= 0.4 + 1e-6


def test_contributions_add_up_and_match_a_small_change(moves, mix):
    w = mix.to_numpy()
    c = allocate.contributions(moves, w)
    es = allocate.expected_shortfall(moves, w)
    assert c.sum() == pytest.approx(es)
    h = 1e-6
    for i in range(3):
        up = w.copy()
        up[i] += h
        assert (tails.empirical(-(moves @ up), 0.975)[1] - es) / h * w[i] == pytest.approx(c[i], abs=1e-5)


def test_regimes_of_a_known_market():
    g = np.random.default_rng(3)
    s, state = np.zeros(4000, int), 0
    for t in range(4000):
        state = state if g.uniform() < 0.98 else 1 - state
        s[t] = state
    x = g.normal(0, np.where(s == 0, 0.006, 0.02))
    m = regime.fit(x, 2)
    assert m.sigma == pytest.approx([0.006, 0.02], rel=0.05)
    assert np.mean((regime.hindsight(x, m)[:, 1] > 0.5) == s) > 0.95
    assert regime.bic(m, 4000) < regime.bic(regime.fit(x, 3), 4000)


def test_only_hindsight_depends_on_the_days_after():
    g = np.random.default_rng(4)
    x = np.concatenate([g.normal(0, 0.006, 500), g.normal(0, 0.02, 100)])
    m = regime.fit(x, 2)
    y = x.copy()
    y[505:] = 0.0001
    assert np.allclose(regime.known(x, m)[:505], regime.known(y, m)[:505])
    assert not np.allclose(regime.hindsight(x, m)[495:505], regime.hindsight(y, m)[495:505])


def test_variance_forecast_uses_the_past_only():
    g = np.random.default_rng(5)
    rv = pd.Series(np.exp(g.normal(-9, 0.5, 900)), pd.bdate_range("2010-01-01", periods=900))
    day = rv.index[800]
    a = har.forecast(har.table(rv), ["day", "week", "month"], str(rv.index[780].date()), str(day.date()))
    other = rv.copy()
    other[rv.index[801]:] *= 50
    b = har.forecast(har.table(other), ["day", "week", "month"], str(rv.index[780].date()), str(day.date()))
    assert np.allclose(a, b)
    assert har.qlike(np.array([1.0]), np.array([1.0]))[0] == 0
    assert har.qlike(np.array([1.0]), np.array([0.5])) > har.qlike(np.array([1.0]), np.array([2.0]))


def test_news_study_does_not_move_its_data(monkeypatch):
    """The first study shifted the same series twice, and announced seven days for eight."""
    from mawja import data
    from mawja.study import volatility

    g = np.random.default_rng(6)
    days = pd.bdate_range("2010-01-01", periods=900)
    tone = pd.Series(g.normal(size=1400), pd.date_range("2009-12-01", periods=1400))
    before = tone.copy()
    monkeypatch.setattr(data, "news", lambda: tone)
    monkeypatch.setattr(data, "vix", lambda: pd.Series(np.exp(g.normal(3, 0.1, 900)), days))
    monkeypatch.setattr(data, "oxford", lambda: {"SPX": pd.DataFrame({"rv5": np.exp(g.normal(-9, 0.5, 900))}, days)})
    volatility.news(str(days[400].date()), str(days[-1].date()), delay=7)
    pd.testing.assert_series_equal(tone, before)
