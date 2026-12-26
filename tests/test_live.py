from datetime import UTC, date, datetime

import numpy as np
import pandas as pd

from mawja import live, sample


def _day(prices: pd.Series, before: pd.Series) -> pd.DataFrame:
    return pd.DataFrame({"cours": prices, "reference": before})


def test_a_line_is_never_rewritten(tmp_path):
    r, w = sample.prices().pct_change().iloc[1:], pd.Series(sample.WEIGHTS)
    f, name = tmp_path / "live" / "x.csv", "invented"
    noon = datetime(2026, 12, 18, 18, tzinfo=UTC)
    assert live.update({name: (r.iloc[:-1], w)}, f, noon) == 1
    first = live.read(f)[0]
    assert first["session"] == "" and float(first["var99"]) > 0
    assert live.update({name: (r.iloc[:-1], w)}, f, noon) == 0             # the same evening, twice
    assert live.update({name: (r, w)}, f, noon) == 1
    rows = live.read(f)
    assert {k: rows[0][k] for k in ("written", "after", "var99", "es975")} == {k: first[k] for k in ("written", "after", "var99", "es975")}
    assert float(rows[0]["loss"]) == round(-float(r.iloc[-1] @ w), 6)
    live.page(f)
    assert "| invented | 1 |" in f.with_name("README.md").read_text()


def test_a_missing_session_is_seen():
    last = pd.Series({"A": 11.0, "B": 21.0})
    one = _day(pd.Series({"A": 12.0, "B": 21.0}), pd.Series({"A": 11.0, "B": 21.0}))
    late = _day(pd.Series({"A": 13.0, "B": 22.0}), pd.Series({"A": 12.5, "B": 21.5}))
    r = live.follow(last, {date(2026, 12, 21): one, date(2026, 12, 23): late})
    assert np.isclose(r.loc["2026-12-21", "A"], 1 / 11) and r.loc["2026-12-21", "B"] == 0
    assert r.loc["2026-12-23"].isna().all()
