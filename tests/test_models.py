import numpy as np
import pandas as pd
import pytest
from scipy import stats

from mawja.models import dependence, garch, methods, tails
from mawja.study import known_law


def test_garch_filter_is_the_recursion():
    r = np.random.default_rng(0).normal(0, 0.01, 50)
    g = garch.Garch(1e-6, 0.03, 0.10, 0.90, np.inf, 1e-4, 0.0)
    v = [1e-4]
    for x in r:
        v.append(1e-6 + (0.03 + 0.10 * (x < 0)) * x**2 + 0.90 * v[-1])
    assert np.allclose(garch.variances(r, g), v)


@pytest.mark.parametrize(("leverage", "student"), [(False, False), (False, True), (True, False), (True, True)])
def test_garch_fit_agrees_with_the_arch_package(leverage, student):
    arch = pytest.importorskip("arch")
    r, _ = known_law.market(1500, seed=5)
    mine = garch.fit(r, leverage, student)
    a = arch.arch_model(r * 100, mean="Zero", vol="GARCH", p=1, o=int(leverage), q=1, dist="t" if student else "normal").fit(disp="off")
    assert mine.loglik == pytest.approx(a.loglikelihood + len(r) * np.log(100), abs=0.5)
    assert mine.beta == pytest.approx(a.params["beta[1]"], abs=0.02)


def test_garch_finds_the_true_law():
    r, _ = known_law.market(20_000, seed=2)
    g = garch.fit(r)
    assert g.beta == pytest.approx(0.90, abs=0.02)
    assert g.gamma == pytest.approx(0.12, abs=0.03)
    assert g.nu == pytest.approx(6, abs=1)
    assert g.persistence < 1


def test_empirical_shortfall_counts_the_last_day_in_part():
    x = np.arange(1.0, 101.0)
    var, es = tails.empirical(x, 0.975)          # two and a half days out of a hundred
    assert var == 98
    assert es == pytest.approx((100 + 99 + 0.5 * 98) / 2.5)


def test_student_formula_against_integration():
    q = np.linspace(0.975, 1, 200_001)[:-1] + 0.025 / 400_000
    direct = np.mean(stats.t.ppf(q, 5)) * np.sqrt(3 / 5) * 0.02
    assert tails.student(0.02, 5, 0.975)[1] == pytest.approx(direct, rel=2e-3)
    assert tails.student(0.02, np.inf, 0.99) == tails.normal(0.02, 0.99)


def test_extreme_law_finds_the_quantile_of_a_fat_tail():
    k = np.sqrt(3 / 5)
    got = np.array([tails.extreme(np.random.default_rng(i).standard_t(5, 1000) * k, 0.99) for i in range(60)]).mean(0)
    true = tails.student(1.0, 5, 0.99)
    assert got[0] == pytest.approx(true[0], rel=0.04)
    assert got[1] == pytest.approx(true[1], rel=0.06)


def test_pareto_fit_is_the_most_likely_one():
    y = stats.genpareto.rvs(0.2, scale=0.5, size=400, random_state=1)
    xi, beta = tails._gpd_fit(y)
    c, _, scale = stats.genpareto.fit(y, floc=0)
    assert tails._gpd_nll(xi, beta, y) <= tails._gpd_nll(c, scale, y) + 0.01


def test_correlation_likelihood_against_scipy(market):
    z = (market / market.std()).to_numpy()[:200]
    s = np.corrcoef(z, rowvar=False)
    c = dependence.path(z, s, 0.03, 0.95)
    slow = -sum(stats.multivariate_normal.logpdf(z[i], cov=c[i]) for i in range(200)) - 200 * 1.5 * np.log(2 * np.pi)
    assert dependence._nll(z, s, 0.03, 0.95) == pytest.approx(slow, rel=1e-6)
    assert np.allclose(np.diagonal(c, axis1=1, axis2=2), 1)


def test_scenarios_carry_the_correlation_of_today(market, mix):
    r = market.to_numpy()
    f = methods.estimate(r, mix.to_numpy(), {"mawja"})
    z, s = methods.shocks(r, f.assets)
    today = dependence.path(z, *f.ties)[-1]
    got = np.corrcoef(methods.scenarios(r, f), rowvar=False)
    assert np.abs(got - today).max() < 0.12
    x = methods.simulate(r, f)
    assert np.allclose(x.std(0), s[-1], rtol=0.06)


def test_no_method_sees_the_future(market, mix):
    """The returns of the day and after are replaced by a crash: the forecasts for that day do not move."""
    day = market.index[700]
    other = market.copy()
    other.loc[day:] = -0.2
    a = methods.replay(market, mix, str(market.index[690].date()), str(day.date()))
    b = methods.replay(other, mix, str(market.index[690].date()), str(day.date()))
    columns = ["sigma", "var99", "es99", "var975", "es975"]
    pd.testing.assert_frame_equal(a[columns], b[columns])
    assert set(a["method"]) == set(methods.METHODS)
    assert (a["es975"] >= a["var975"]).all() and (a["var99"] > a["var975"]).all()


def test_one_position_uses_the_portfolio_methods(market):
    one = market[["SHARES"]]
    d = methods.replay(one, pd.Series({"SHARES": 1.0}), str(one.index[600].date()), str(one.index[610].date()))
    assert set(d["method"]) == {"history", "normal", "garch_t", "filtered", "extreme", "mawja"}
    assert np.allclose(d.loc[d["method"] == "mawja", "var99"], d.loc[d["method"] == "extreme", "var99"])


def test_the_main_method_is_right_on_a_known_market():
    beyond = days = 0
    for seed in range(4):
        r, _ = known_law.market(1600, seed=50 + seed)
        x = pd.DataFrame({"x": r}, index=pd.bdate_range("2000-01-03", periods=1600))
        d = methods.replay(x, pd.Series({"x": 1.0}), str(x.index[1000].date()), str(x.index[-1].date()), ["mawja"], every=20)
        beyond, days = beyond + int((d["loss"] > d["var99"]).sum()), days + len(d)
    assert 0.005 < beyond / days < 0.017
