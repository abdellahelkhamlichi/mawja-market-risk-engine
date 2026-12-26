import io

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from mawja import sample, service
from mawja.api.main import app
from mawja.report import make


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _csv(d: pd.DataFrame) -> bytes:
    out = io.StringIO()
    d.to_csv(out, index_label="date")
    return out.getvalue().encode()


def test_send_prices_then_ask(client):
    r = client.post("/v1/markets", files={"file": ("mine.csv", _csv(sample.prices().iloc[-700:]))})
    assert r.status_code == 201 and r.json()["days"] == 699
    key = r.json()["id"]
    x = client.post("/v1/risk", json={"market": key, "weights": {"SHARES": 3, "BONDS": 1}, "value": 2000}).json()
    assert 0 < x["var99"] < 0.2 and x["es975_money"] == pytest.approx(2000 * x["es975"])
    assert sum(p["share_of_risk"] for p in x["positions"]) == pytest.approx(1)
    assert {p["name"]: p["weight"] for p in x["positions"]}["SHARES"] == 0.75
    assert [d["code"] for d in x["doubts"]][0] == "short"
    assert x["last_year"]["days"] == 250


def test_what_is_refused(client):
    assert client.post("/v1/risk", json={"market": "nothing"}).status_code == 404
    assert client.post("/v1/risk", json={"weights": {"SHARES": -1, "BONDS": 2}}).status_code == 422
    assert client.post("/v1/risk", json={"weights": {"MOON": 1}}).status_code == 422
    for bad in (b"", b"a,b\n1,2\n", _csv(sample.prices().iloc[:100]), _csv(-sample.prices()), _csv(pd.concat([sample.prices(), sample.prices()]))):
        assert client.post("/v1/markets", files={"file": ("x.csv", bad)}).status_code == 422


def test_stress_and_reverse(client):
    x = client.post("/v1/stress", json={"shock": {"SHARES": -0.3}, "loss": 0.1}).json()
    assert x["shock"]["moves"]["SHARES"] == -0.3 and x["shock"]["moves"]["FAR_SHARES"] < -0.1
    assert x["shock"]["low"] < x["shock"]["gain"] < x["shock"]["high"] < 0
    w = pd.Series(sample.WEIGHTS)
    assert float(pd.Series(x["reverse"]["moves"]) @ w) == pytest.approx(-0.1, abs=1e-5)
    assert x["past"] == [] and len(x["worst"]) == 3


def test_ceiling_is_respected(client):
    now = client.post("/v1/risk", json={"check": False}).json()["es975"]
    x = client.post("/v1/rebalance", json={"ceiling": 0.8 * now, "high": 0.6}).json()
    assert x["reached"] and x["es_after"] <= 0.8 * now * 1.001
    assert sum(p["after"] for p in x["weights"]) == pytest.approx(1)
    assert client.post("/v1/rebalance", json={"ceiling": 2 * now}).json()["traded"] == 0
    assert not client.post("/v1/rebalance", json={"ceiling": 0.05 * now}).json()["reached"]


def test_backtest_and_regime(client):
    x = client.get("/v1/backtest/sample/mawja?days=60").json()
    assert len(x["days"]) == 60 and x["count"]["expected"] == pytest.approx(0.6)
    s = client.get("/v1/regime/sample").json()["states"]
    assert sum(k["tonight"] for k in s) == pytest.approx(1)
    assert [k["volatility_per_year"] for k in s] == sorted(k["volatility_per_year"] for k in s)


def test_doubt_when_a_position_never_moves():
    p = sample.prices().copy()
    p["QUIET"] = np.where(np.arange(len(p)) % 3 == 0, np.linspace(100, 130, len(p)), np.nan)
    m = service.Market("x", p.ffill().bfill().pct_change().iloc[1:], pd.Series(1 / 6, p.columns))
    assert "still" in [d["code"] for d in service.risk(m)["doubts"]]


def test_note_is_one_page_in_both_languages():
    m = service.Desk().get("sample")
    for language in ("en", "fr"):
        pdf = make(m, language=language)
        assert pdf.startswith(b"%PDF") and pdf.count(b"/Type /Page\n") <= 1
