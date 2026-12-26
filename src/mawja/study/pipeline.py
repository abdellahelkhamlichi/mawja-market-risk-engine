"""Run the whole study: small files from which every published number is taken.

The files of `artifacts/evidence` were written once, by the versions tagged `freeze` (design, test) and `freeze-2` (corrected, second), and are not written
again. A new run goes to `artifacts/again` and is compared with them.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import pandas as pd

from mawja import data
from mawja.config import EVIDENCE, ROOT, settings
from mawja.study import allocation, backtests, known_law, regimes, stress, volatility

AGAIN = ROOT / "artifacts" / "again"
CHANGED = {"design/stress", "test/stress", "test/casablanca_shares", "design/news", "test/news"}          # corrected after the first test


def _save(folder: Path, name: str, x) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}.json").write_text(json.dumps(x, indent=1, default=str) + "\n")


def _daily(folder: Path, name: str, d: pd.DataFrame) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    x = d.copy()
    for c in x.select_dtypes("float").columns:
        x[c] = x[c].round(7)
    x.to_parquet(folder / f"{name}.parquet", compression="zstd")


def sources() -> dict:
    """Do the copies of the same prices agree?"""
    a, b = data.world_prices().loc[:"2026-06-05"], data.world_witness()
    j = a.index.intersection(b.index)
    gap = (a.loc[j].pct_change() - b.loc[j].pct_change()).abs().max().max()
    long, off = data._long("MASI"), data.masi_official()
    k = long.index.intersection(off.index)
    d = (long[k] / off[k] - 1).abs()
    q = data.masi_long()
    m = q.index.intersection(long.index)
    e = (q[m] / long[m] - 1).abs()
    return {"funds_days_compared": len(j), "funds_largest_gap": float(gap), "index_days_compared": len(k), "index_days_apart": int((d > 5e-4).sum()),
            "index_worst_day": str(d.idxmax().date()), "index_worst_gap": float(d.max()), "older_index_days_compared": len(m),
            "older_index_days_apart": int((e > 5e-4).sum()), "older_index_worst_gap": float(e.max()),
            "untraded": (~data.traded()).mean().round(4).to_dict(), "world_first": str(data.returns("world").index[0].date()),
            "funds_first": str(a.index[0].date()), "index_first": str(q.index[0].date())}


def corrected() -> None:
    """The parts that were corrected after the first test, on the same days. Not blind any more."""
    folder = AGAIN / "corrected"
    p = settings()["periods"]
    d = backtests.replay("casablanca", "2013-01-01", "2026-12-18")
    _daily(folder, "casablanca_shares", d)
    _save(folder, "casablanca_shares", backtests.judge(d))
    e = stress.run(p["test"][0], str((pd.Timestamp(p["later"][1]) - pd.Timedelta(days=32)).date()))
    _save(folder, "stress", {"events": e.to_dict("records"), "summary": stress.summary(e), "range": stress.inside(e)})
    _save(folder, "news", [volatility.news("2013-01-01", "2022-02-28", delay=k) for k in (1, 7)])


def second() -> None:
    """Portfolios never opened before the second freeze."""
    folder = AGAIN / "second"
    for name, first in (("funds", "2008-04-10"), ("quiet", "2013-01-01"), ("many", "2024-01-01")):
        d = backtests.replay(name, first, "2026-12-18")
        _daily(folder, name, d)
        _save(folder, name, backtests.judge(d))
    e = stress.run("2008-04-10", "2026-05-05", settings()["second_test"]["driver"], "funds")
    _save(folder, "stress", {"events": e.to_dict("records"), "summary": stress.summary(e), "range": stress.inside(e)})
    _save(folder, "portfolios", {k: list(data.returns(k).columns) for k in ("funds", "quiet", "many")})


def run(part: str, say=print) -> None:
    """`design` uses the years before 2013 only, `test` opens the rest; then `corrected` and `second`."""
    if part in ("corrected", "second"):
        return {"corrected": corrected, "second": second}[part]()
    p = settings()["periods"]
    folder = AGAIN / part
    first, last = p["design"] if part == "design" else (p["test"][0], p["later"][1])
    end = p["design"][1] if part == "design" else p["test"][1]
    clock = time.time()

    def step(name: str) -> None:
        say(f"{time.time() - clock:6.0f} s  {name}")

    if part == "design":
        _save(folder, "known_law", known_law.run())
        step("simulated markets")
    d = backtests.world(first, last)
    _daily(folder, "world", d)
    _save(folder, "world", backtests.judge(d[d["day"] <= end]))
    if last != end:
        _save(folder, "world_later", backtests.judge(d[d["day"] > end], leaders=False))
    step("world mix")
    old = ("2004-01-01", "2012-12-31") if part == "design" else ("2013-01-01", "2022-02-28")
    _save(folder, "markets", backtests.markets(*old).to_dict("records"))
    step("world indices")
    if part == "test":
        _save(folder, "sources", sources())
        for name, table in (("casablanca_index", backtests.index()), ("casablanca_shares", backtests.shares())):
            _daily(folder, name, table)
            _save(folder, name, backtests.judge(table))
            step(name)
    e = stress.run(first, str((pd.Timestamp(last) - pd.Timedelta(days=32)).date()))
    _save(folder, "stress", {"events": e.to_dict("records"), "summary": stress.summary(e), "range": stress.inside(e)})
    step("stress tests")
    f, s = regimes.run(first, end)
    _daily(folder, "regimes", f)
    _save(folder, "regimes", s)
    step("regimes")
    g, o = allocation.run(first, end)
    _daily(folder, "allocation", g)
    _save(folder, "allocation", allocation.summary(g, o))
    o.round({c: 5 for c in o.select_dtypes("float").columns}).to_csv(folder / "orders.csv", index=False)
    step("allocation")
    m = volatility.markets(*old)
    _save(folder, "volatility", m.to_dict("records"))
    _save(folder, "news", [volatility.news(*old, delay=k) for k in (1, 7)])
    step("volatility and news")


def _numbers(x, name: str = "") -> dict[str, float]:
    if isinstance(x, dict):
        return {k: v for key, y in x.items() for k, v in _numbers(y, f"{name}/{key}").items()}
    if isinstance(x, list):
        return {k: v for i, y in enumerate(x) for k, v in _numbers(y, f"{name}/{i}").items()}
    return {name: float(x)} if isinstance(x, int | float) else {}


def compare(part: str) -> list[dict]:
    """Largest gap between the new run and the evidence, file by file."""
    rows = []
    for f in sorted((AGAIN / part).glob("*.json")):
        kept = EVIDENCE / part / f.name
        new, old = json.loads(f.read_text()), json.loads(kept.read_text())
        a, b = _numbers(new), _numbers(old)
        gap = max((abs(a[k] - b[k]) for k in a.keys() & b.keys()), default=0.0)
        name = f"{part}/{f.stem}"                # p-values drawn by simulation move by a few thousandths from one version of scipy to the next
        rows.append({"file": name, "gap": gap, "same": new == old or (bool(a.keys() & b.keys()) and gap < 0.01), "corrected_since": name in CHANGED})
    return rows
