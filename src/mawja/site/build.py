"""The public page: one file, every number taken from the evidence."""

from __future__ import annotations

import base64
import json
from pathlib import Path

import numpy as np
import pandas as pd

from mawja.config import EVIDENCE, settings
from mawja.study import facts

HERE = Path(__file__).parent


def _days(name: str, last: str | None = None, first: str | None = None, use: tuple[str, ...] = ("history", "normal", "mawja")) -> dict:
    """Losses and limits in thousandths of a percent. A gain is written 0."""
    d = pd.read_parquet(EVIDENCE / f"{name}.parquet")
    d = d[(d["day"] <= (last or "2100")) & (d["day"] >= (first or "1900"))]
    limit = d.pivot(index="day", columns="method", values="var99")
    loss = d[d["method"] == "mawja"].set_index("day")["loss"]
    out = {"loss": np.round(loss.clip(lower=0) * 1e5).astype(int).tolist(), "days": [int(x) for x in (loss.index - pd.Timestamp("1970-01-01")).days]}
    for m in use:
        wall, shown = np.round(limit[m].to_numpy() * 1e5).astype(int), np.array(out["loss"])
        over = (loss > limit[m]).to_numpy()
        out[m] = np.where(over, np.minimum(wall, shown - 1), np.maximum(wall, shown)).tolist()       # rounding must not change who passes
    return out


def stress() -> dict:
    """How each position follows the American shares on their bad days, learned on the design and test years. Kept in the evidence."""
    kept = EVIDENCE / "final" / "links.json"
    if not kept.exists():
        from mawja import data
        from mawja.stress import scenarios as S

        r, w = data.returns("world"), data.weights("world")
        cov = S.covariance_of_bad_days(r, "SPY")
        out = {"slope": S.spread({"SPY": 1.0}, cov).round(5).to_dict(), "weight": w.to_dict(), "doubt": round(S.doubt(["SPY"], cov, w, 20), 5)}
        kept.parent.mkdir(parents=True, exist_ok=True)
        kept.write_text(json.dumps(out, indent=1) + "\n")
    return json.loads(kept.read_text())


def data() -> dict:
    m = facts.markets()
    rows = facts.load("test/markets")
    alloc = {x["name"]: x for x in facts.load("test/allocation")["rows"]}
    rules = {x["name"]: round(x["ratio"], 2) for x in facts.load("test/regimes")["rules"]}
    before, after = (facts.by_method(k)["mawja"] for k in ("test/casablanca_shares", "corrected/casablanca_shares"))
    quiet = facts.by_method("second/quiet")["mawja"]
    broken = _days("test/casablanca_shares", "2017-12-31", use=("mawja",))
    broken["fixed"] = _days("corrected/casablanca_shares", "2017-12-31", use=("mawja",))["mawja"]
    events = [{"day": x["first"][:10], "shares": round(x["shares"], 4), "loss": round(x["loss"], 4), "said": round(x["bad_days"], 4), "alone": round(x["alone"], 4)}
              for x in facts.load("corrected/stress")["events"]]
    return {
        "world": _days("test/world", settings()["periods"]["test"][1]), "masi": _days("test/casablanca_index"), "broken": broken,
        "markets": {k: [[r["market"], round(r["count"]["share"], 5), int(r["count"]["p"] > 0.05)] for r in rows if r["method"] == k] for k in ("history", "normal", "mawja")},
        "pool": {k: {"ok": x["count_ok"], "n": x["markets"], "again": round(x["again"], 4), "days": x["days"]} for k, x in m.items()},
        "shares": {"beyond": before["count"]["beyond"], "expected": round(before["count"]["expected"]), "limit": before["var99"], "fixed": after["var99"],
                   "fixed_beyond": after["count"]["beyond"]},
        "quiet": {"beyond": quiet["count"]["beyond"], "expected": round(quiet["count"]["expected"]), "share": quiet["count"]["share"]},
        "links": stress() | {"names": settings()["names"]}, "events": events, "range": facts.load("second/stress")["range"],
        "alloc": {k: {"beyond": x["beyond"]["beyond"], "expected": round(x["beyond"]["expected"]), "gain": x["gain"], "deepest": x["deepest"], "es": x["es975"]} for k, x in alloc.items()},
        "rules": rules, "news": round(facts.load("test/news")[0]["adds"][2]["p"], 2), "bunch": round(facts.by_method("test/world")["mawja"]["order"]["p"], 3),
        "failed": sum(not x["ok"] for x in facts.expectations() + facts.second()), "expected": len(facts.expectations() + facts.second()),
        "power": {x["forecast"] + str(x["days"]): round(x["count"], 2) for x in facts.load("design/known_law")["power"]},
    }


def build(out: Path) -> int:
    page = (HERE / "template.html").read_text()
    for w in ("400-normal", "400-italic", "800-normal"):
        page = page.replace(f"/*FONT {w}*/", "data:font/woff2;base64," + base64.b64encode((HERE / "fonts" / f"alegreya-sans-latin-{w}.woff2").read_bytes()).decode())
    page = page.replace("/*DATA*/null", json.dumps(data(), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page)
    return len(page.encode())
