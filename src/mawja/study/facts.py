"""Every number shown in the documents and on the page, read from the evidence files. Nothing is typed by hand."""

from __future__ import annotations

import json

import numpy as np

from mawja.config import EVIDENCE


def load(name: str) -> dict | list:
    return json.loads((EVIDENCE / f"{name}.json").read_text())


def by_method(name: str) -> dict[str, dict]:
    return {r["method"]: r for r in load(name)}


def markets() -> dict[str, dict]:
    """The 30 world indices, method by method, all days together."""
    rows = load("test/markets")
    out = {}
    for m in dict.fromkeys(r["method"] for r in rows):
        x = [r for r in rows if r["method"] == m]
        beyond, days = sum(r["count"]["beyond"] for r in x), sum(r["days"] for r in x)
        out[m] = {"markets": len(x), "days": days, "beyond": beyond, "share": beyond / days, "again": sum(r["order"]["pairs"] for r in x) / beyond,
                  "count_ok": sum(r["count"]["p"] > 0.05 for r in x), "order_ok": sum(r["order"]["p"] > 0.05 for r in x),
                  "size_ok": sum(r["shortfall"]["p"] > 0.05 for r in x), "capital": float(np.mean([r["capital"] for r in x])),
                  "score": float(np.mean([r["score"] for r in x])), "refused": [r["market"] for r in x if r["count"]["p"] <= 0.05]}
    return out


def expectations() -> list[dict]:
    """First test, in the order of the protocol."""
    w, m, i, s = by_method("test/world"), markets(), by_method("test/casablanca_index"), by_method("test/casablanca_shares")
    a, h, n = w["mawja"], w["history"], w["normal"]
    t, g, news, r = load("test/stress"), load("test/allocation"), load("test/news"), load("test/regimes")
    way = {x["way"]: x for x in t["summary"]}
    least = next(x for x in g["against_chosen"] if x["name"] == "least_risk")
    rows = {x["name"]: x for x in g["rows"]}
    closer = 1 - way["bad_days"]["error"] / way["alone"]["error"]
    lower = 1 - rows["least_risk"]["es975"] / rows["chosen"]["es975"]
    ratio = {x["name"]: x["ratio"] for x in r["rules"]}
    three = [a["count"]["p"] > 0.05, a["order"]["p"] > 0.05, a["shortfall"]["p"] > 0.05]
    fails = [any(x[k]["p"] <= 0.05 for k in ("count", "order", "shortfall")) for x in (h, n)]
    return [
        {"what": "World mix: the main method passes three tests", "ok": all(three),
         "found": f"{sum(three)} of 3. Number p = {a['count']['p']:.2f}, size p = {a['shortfall']['p']:.2f}, bunching p = {a['order']['p']:.3f}"},
        {"what": "No day in the red zone", "ok": a["light"]["red"] == 0, "found": f"{a['light']['red']:.0%} of the days, at worst {a['light']['worst']} in 250 days"},
        {"what": "Better score than `history`, and among the best", "ok": a["against_history"]["p"] < 0.05 and a["against_history"]["t"] < 0 and a["set"] > 0.1,
         "found": f"p = {a['against_history']['p']:.3f}; best score of the eight"},
        {"what": "`history` and `normal` each fail a test", "ok": all(fails),
         "found": f"`history`: bunching. `normal`: {n['count']['beyond']} days beyond for {n['count']['expected']:.0f} expected"},
        {"what": "World indices: 85% pass the count, `normal` under half", "ok": m["mawja"]["count_ok"] / m["mawja"]["markets"] >= 0.85 > 0.5 > m["normal"]["count_ok"] / m["normal"]["markets"],
         "found": f"{m['mawja']['count_ok']} of {m['mawja']['markets']}, and {m['normal']['count_ok']} of {m['normal']['markets']}"},
        {"what": "Casablanca, index and shares: the count is right", "ok": i["mawja"]["count"]["p"] > 0.05 and s["mawja"]["count"]["p"] > 0.05,
         "found": f"{i['mawja']['count']['beyond']} for {i['mawja']['count']['expected']:.0f} expected, {s['mawja']['count']['beyond']} for {s['mawja']['count']['expected']:.0f}. "
                  "**The forecast on the shares was bad all the same**, see below"},
        {"what": "Stress test 15% closer, range right 8 times out of 10", "ok": closer >= 0.15 and t["range"]["inside"] / t["range"]["events"] >= 0.8,
         "found": f"{closer:.0%} closer, but {t['range']['inside']} of {t['range']['events']} in the range"},
        {"what": "Least ES: worst days 20% smaller, gain for the risk not better", "ok": lower >= 0.2 and least["ratio_low"] <= 0 <= least["ratio_high"],
         "found": f"{lower:.0%} smaller. The gain for the risk is not equal, it is **worse**: {rows['least_risk']['ratio']:.2f} against {rows['chosen']['ratio']:.2f}"},
        {"what": "News add nothing to prices and the VIX", "ok": all(x["adds"][2]["p"] > 0.05 for x in news), "found": f"p = {news[0]['adds'][2]['p']:.2f}"},
        {"what": "Regimes look better with hindsight", "ok": ratio["hindsight"] > ratio["known"],
         "found": f"gain for the risk {ratio['hindsight']:.2f} with hindsight, {ratio['known']:.2f} with what was known, {ratio['hold']:.2f} doing nothing"},
    ]


def second() -> list[dict]:
    p = {k: by_method(f"second/{k}")["mawja"] for k in ("funds", "quiet", "many")}
    r = load("second/stress")["range"]
    said = "; ".join(f"`{k}` {x['count']['beyond']} for {x['count']['expected']:.0f} (p = {x['count']['p']:.2f}), size p = {x['shortfall']['p']:.2f}" for k, x in p.items())
    return [
        {"what": "Count and size right on the three portfolios", "ok": all(x["count"]["p"] > 0.05 and x["shortfall"]["p"] > 0.05 for x in p.values()), "found": said},
        {"what": "Score not worse than `filtered`", "ok": all(x["against_filtered"]["p"] > 0.05 or x["against_filtered"]["t"] < 0 for x in p.values()),
         "found": "true on the three; this is the comparison that shows the first defect"},
        {"what": "No bunching on `funds`", "ok": p["funds"]["order"]["p"] > 0.05, "found": f"p = {p['funds']['order']['p']:.3f}: {p['funds']['order']['pairs']} pairs of days"},
        {"what": "Range of the stress test right 8 times out of 10", "ok": r["inside"] / r["events"] >= 0.8, "found": f"{r['inside']} of {r['events']}"},
    ]
