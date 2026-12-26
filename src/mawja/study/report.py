"""docs/results.md and the tables of the README files, from the evidence."""

from __future__ import annotations

import re

import numpy as np
import pandas as pd

from mawja.config import EVIDENCE, ROOT
from mawja.study import facts

WORDS = {"history": "history: 500 days replayed", "normal": "normal: bell curve, RiskMetrics", "garch_t": "garch_t: GARCH, Student tails", "filtered": "filtered: shocks at today's volatility",
         "extreme": "extreme: the same, Pareto tail", "simulated": "simulated: 20,000 draws, all positions", "scenarios": "scenarios: past days, all positions",
         "mawja": "**mawja: scenarios, Pareto tail**", "five_minutes": "five_minutes: volatility from five-minute prices"}


def p_(x: float) -> str:
    text = "< 0.001" if x < 0.001 else f"{x:.3f}"
    return f"**{text}**" if x <= 0.05 else text


def table(rows: dict[str, dict]) -> str:
    out = ["| Method | Beyond the VaR | Expected | Count, p | Bunching, p | Size, p | Days in red | Score | Capital |", "|---|---|---|---|---|---|---|---|---|"]
    for m, r in rows.items():
        out.append(f"| {WORDS[m]} | {r['count']['beyond']} | {r['count']['expected']:.0f} | {p_(r['count']['p'])} | {p_(r['order']['p'])} | {p_(r['shortfall']['p'])} | "
                   f"{r['light']['red']:.1%} | {r['score']:.3f} | {r['capital']:.1%} |")
    return "\n".join(out)


def checks(rows: list[dict]) -> str:
    return "\n".join(["| Expectation | Result | |", "|---|---|---|"] + [f"| {r['what']} | {r['found']} | {'yes' if r['ok'] else '**no**'} |" for r in rows])


def results() -> str:
    w, m, first, again = facts.by_method("test/world"), facts.markets(), facts.expectations(), facts.second()
    i, s, c = (facts.by_method(k) for k in ("test/casablanca_index", "test/casablanca_shares", "corrected/casablanca_shares"))
    st, cs, s2 = facts.load("test/stress"), facts.load("corrected/stress"), facts.load("second/stress")
    g, r, news, v = facts.load("test/allocation"), facts.load("test/regimes"), facts.load("corrected/news"), facts.load("test/volatility")
    law, src, later = facts.load("design/known_law"), facts.load("test/sources"), facts.by_method("test/world_later")
    way = {x["way"]: x for x in st["summary"]}
    power = {(x["forecast"], x["days"]): x for x in law["power"]}
    gap = {x["method"]: x for x in law["distance"]}
    alloc = {x["name"]: x for x in g["rows"]}
    rule = {x["name"]: x for x in r["rules"]}
    better = sum(x["har"] < x["garch"] for x in v)
    clear = sum(x["har"] < x["garch"] and x["p_har_garch"] < 0.05 for x in v)
    mean = {k: float(np.mean([x[k] for x in v])) for k in ("ewma", "garch", "har")}
    label = {"chosen": "The chosen mix", "equal": "One ninth each", "least_risk": "Least ES", "under_limit": "Chosen mix, ES under 1.5%"}
    d = pd.read_parquet(EVIDENCE / "test" / "world.parquet")
    d = d[(d["method"] == "mawja") & (d["day"] <= "2026-06-05")]
    b = (d["loss"] > d["var99"]).to_numpy()
    days = d["day"].to_numpy()
    pairs = "; ".join(f"{pd.Timestamp(days[k]).date()} and {pd.Timestamp(days[k + 1]).date()}" for k in range(len(b) - 1) if b[k] and b[k + 1])
    covid = next(x for x in st["events"] if x["first"].startswith("2020-02"))
    start = {x["first"][:4]: x for x in r["starts"]}
    crises = "\n".join(f"| {x['first'][:10]} to {x['last'][:10]} | {x['shares']:.0%} | {x['loss']:.1%} | {x['alone']:.1%} | {x['today']:.1%} | {x['bad_days']:.1%} |"
                       for x in sorted(st["events"], key=lambda x: x["shares"])[:8])
    return f"""# Results

Written by `mawja docs` from the files of `artifacts/evidence`. The questions, the tests and the expectations were committed first: see [protocol.md](protocol.md).

**VaR 99%** is the loss that should be passed one day in a hundred. **ES 97.5%** is the average loss of the worst days, two and a half in a hundred.
In the tables, a p-value in bold (0.05 or less) means that the test refuses the method.

## 1. First test, 2013 to 2026

{checks(first)}

{sum(x['ok'] for x in first)} expectations of {len(first)} hold.

### World mix, {w['mawja']['days']:,} days

{table(w)}

- *Score*: joint loss of Fissler and Ziegel for VaR and ES at 97.5%, lower is better. *Capital*: average amount asked by the Basel rule of the traffic
  lights (60-day average of the VaR, ten days, a multiplier that grows with the days beyond), in share of the portfolio.
- The bell curve says one day in a hundred; it was passed one day in {1 / w['normal']['count']['share']:.0f}.
- `history` has an acceptable number of days beyond, but they come together, and it asks for {w['history']['capital'] / w['mawja']['capital'] - 1:.0%} more capital than the main method.
- The main method is refused by the bunching test (p = {w['mawja']['order']['p']:.3f}). It has {w['mawja']['order']['pairs']} pairs of days in a row: {pairs}.
- Methods that look at the positions one by one (`simulated`, `scenarios`, `mawja`) have the three best scores. The gap with `filtered` and `extreme` is within luck.

Last months, 8 June to 20 November 2026: {later['mawja']['count']['beyond']} day beyond for {later['mawja']['count']['expected']:.1f} expected on {later['mawja']['days']} days. Too short to conclude.

### The same method, untouched, on {m['mawja']['markets']} world indices, {m['mawja']['days']:,} forecasts

| Method | Markets where the count is right | Bunching right | Size right | Beyond the VaR | Chance of another one the day after |
|---|---|---|---|---|---|
""" + "\n".join(f"| {WORDS[k]} | {x['count_ok']} of {x['markets']} | {x['order_ok']} | {x['size_ok']} | {x['share']:.2%} | {x['again']:.1%} |" for k, x in m.items()) + f"""

The last column is the clearest view of bunching. After a day beyond the VaR, `history` is passed again the next day {m['history']['again']:.0%} of the time, the main method {m['mawja']['again']:.0%},
as on any other day. The count refuses the main method on {', '.join(m['mawja']['refused'])}. Portugal is left out of the 31 indices: its file starts too late.

Five-minute prices give a better volatility (section 4), but not a better VaR here: the night is not in them.

### Casablanca

Index (MASI), {i['mawja']['days']:,} days since 2006:

{table(i)}

Eight shares, {s['mawja']['days']:,} days since March 2013, as the first test found them:

{table(s)}

**The count was right and the forecast was bad.** `mawja` and `scenarios` ask for a VaR of {s['mawja']['var99']:.1%} and {s['scenarios']['var99']:.1%} on average, the others about {s['filtered']['var99']:.1%}, and their score is as bad as that of `history`.
Cosumar did not move on two days out of three in 2012 to 2014; the volatility model took still days for calm. After the correction, on the same days, **not blind any more**:

{table(c)}

## 2. Second test, on portfolios never opened

{checks(again)}

{sum(x['ok'] for x in again)} expectations of {len(again)} hold. The two corrections do what they should. Two weaknesses remain:

- on shares that rarely trade (`quiet`), the VaR is too low: it is passed on {facts.by_method('second/quiet')['mawja']['count']['share']:.1%} of the days instead of 1%. The program now says so when a position often stands still;
- on `many`, {facts.by_method('second/many')['mawja']['days']} days only, the losses beyond the limit are larger than announced.

Ten other funds, {facts.by_method('second/funds')['mawja']['days']:,} days since April 2008:

{table(facts.by_method('second/funds'))}

Four quiet shares of Casablanca:

{table(facts.by_method('second/quiet'))}

Twenty other shares of Casablanca:

{table(facts.by_method('second/many'))}

## 3. Can the judge be trusted?

Invented markets, where the true risk is known (design stage, before the first test).

| Forecast | Refused by the count, 1 year | 13 years | Refused by the size test, 1 year | 13 years |
|---|---|---|---|---|
""" + "\n".join(f"| {label_} | {power[k, 250]['count']:.0%} | {power[k, 3300]['count']:.0%} | {power[k, 250]['shortfall']:.0%} | {power[k, 3300]['shortfall']:.0%} |" for k, label_ in (
        ("true", "Perfect (should be 5%)"), ("10% too low", "10% too low"), ("20% too low", "20% too low"), ("30% too low", "30% too low"), ("bell curve", "Right volatility, bell curve"))) + f"""

One year of data almost never sees a limit 10% too low. A year in the green proves little.

Average distance to the true VaR of the day: {', '.join(f"`{k}` {x['gap']:.0%}" for k, x in gap.items())}.

## 4. Stress tests, judged like forecasts

{st['range']['events']} stretches of 20 days in which American shares lost at least 5%, since 2013. Given only that fall, the loss on the whole portfolio is guessed.

| Way to guess | Average error | Guess too low |
|---|---|---|
| Only the shares move | {way['alone']['error']:.2%} | {way['alone']['too_low']} times |
| Links of the last days | {way['today']['error']:.2%} | {way['today']['too_low']} |
| **Links of the bad days** | **{way['bad_days']['error']:.2%}** | {way['bad_days']['too_low']} |
| All links pushed to one | {way['one']['error']:.2%} | {way['one']['too_low']} |

Pushing all links to one is a common recipe: each position moves by the same number of its own volatilities, for or against the shares. It is the worst guess of the four. In February and March 2020, the portfolio lost {covid['loss']:.1%}; the best guess said {covid['bad_days']:.1%}, and moving the shares
alone said {covid['alone']:.1%}. Even the best way is too low in the largest crisis.

The 90% range held {st['range']['inside']} losses of {st['range']['events']} in the first test, {cs['range']['inside']} after the correction (same events), and {s2['range']['inside']} of {s2['range']['events']} in the second test.

| 20 days | American shares | Portfolio | Shares alone | Last days | Bad days |
|---|---|---|---|---|---|
{crises}

## 5. Volatility, and whether the news help

On {len(v)} indices, 2013 to February 2022, tomorrow's variance is announced and compared with the one measured every five minutes (loss of Patton, lower is better):
RiskMetrics {mean['ewma']:.3f}, GARCH {mean['garch']:.3f}, five-minute variances {mean['har']:.3f}. Five-minute prices win on {better} of {len(v)} markets, clearly on {clear}.

For the S&P 500, {news[0]['days']:,} days:

| Signal added | To what | Change of the loss | p |
|---|---|---|---|
""" + "\n".join(f"| {a} | {b} | {-x['gain']:+.1%} | {p_(x['p'])} |" for (a, b), x in zip((("Tone of the news", "prices"), ("VIX", "prices"), ("Tone of the news", "prices and VIX")), news[0]["adds"], strict=True)) + f"""

The tone of the newspapers adds nothing. Here it is known one day later, which is generous: the index is published once a week. With seven days, the result is the same (p = {news[1]['adds'][2]['p']:.2f}).
This last figure was computed again: a mistake in the first run had made it eight days, found when the whole study was run a second time. The conclusion did not move.

## 6. Calm and rough states

A hidden Markov model with three states. Rule: stay out when tomorrow is probably rough.

| | Gain per year | Volatility | Gain for the risk | Deepest fall |
|---|---|---|---|---|
""" + "\n".join(f"| {n} | {rule[k]['gain']:.1%} | {rule[k]['volatility']:.1%} | {rule[k]['ratio']:.2f} | {rule[k]['deepest']:.0%} |" for k, n in (
        ("hold", "Do nothing"), ("known", "Rule, with what was known"), ("hindsight", "Rule, with hindsight (impossible)"))) + f"""

Hindsight more than triples the advantage of the rule. With what was known, the advantage cannot be told apart from luck: interval of the difference {r['known_against_hold'][0]:+.2f} to {r['known_against_hold'][1]:+.2f}.
In 2020, the rough state began on {start['2020']['first']} and was recognised {start['2020']['late']} sessions later, after a loss of {-start['2020']['gain_before_alarm']:.1%}.

## 7. Watching the worst days when choosing the mix

Monthly, 0.05% paid on what is bought or sold.

| | Gain per year | Volatility | Gain for the risk | ES 97.5% that came | Deepest fall | Traded per year | Beyond its own VaR |
|---|---|---|---|---|---|---|---|
""" + "\n".join(f"| {label[k]} | {x['gain']:.1%} | {x['volatility']:.1%} | {x['ratio']:.2f} | {x['es975']:.2%} | {x['deepest']:.0%} | {x['traded_per_year']:.0%} | {x['beyond']['beyond']} for {x['beyond']['expected']:.0f} |" for k, x in alloc.items()) + f"""

- The mix with the least ES keeps its promise on ordinary bad days, and still falls {alloc['least_risk']['deepest']:.0%} at the deepest, as much as the chosen mix: it was full of bonds in 2022.
- Its gain for the risk is worse than that of the chosen mix, and this is not luck.
- **It passes its own VaR {alloc['least_risk']['beyond']['beyond']} times for {alloc['least_risk']['beyond']['expected']:.0f} expected.** A mix chosen on the scenarios that measure it always looks safer than it is.
- Keeping the chosen mix and moving only when the ES passes a ceiling changes little.

## 8. Checks on the data

- The two copies of the fund prices agree on {src['funds_days_compared']:,} days, the largest difference being {src['funds_largest_gap'] * 1e4:.1f} hundredths of a percent. Both come from Yahoo Finance: this checks the copies, not Yahoo.
- The Casablanca index of the exchange and the long file differ on {src['index_days_apart']} days of {src['index_days_compared']}. The largest gap is on {src['index_worst_day']}: {src['index_worst_gap']:.1%}. The exchange was right, the next opening shows it.
- Casablanca prices are corrected for splits, not for dividends. The day a dividend is paid looks like a small loss.
"""


def readme_table(french: bool) -> str:
    w, m, i = facts.by_method("test/world"), facts.markets(), facts.by_method("test/casablanca_index")
    head = ("| | Prévu | Courbe en cloche | 500 jours rejoués | **MAWJA** |" if french else "| | Expected | Bell curve | 500 days replayed | **MAWJA** |")
    label = (["Portefeuille mondial, jours au-delà de la limite", "Bourse de Casablanca (MASI), jours au-delà", "30 indices mondiaux où le compte est bon", "Risque d'un second dépassement le lendemain"]
             if french else ["World mix, days beyond the limit", "Casablanca (MASI), days beyond", "World indices where the count is right, of 30", "Chance of a second day beyond, the day after"])

    def pct(x: float) -> str:
        return f"{x * 100:.0f} %" if french else f"{x:.0%}"

    rows = [[f"{w['mawja']['count']['expected']:.0f}", *(str(w[k]["count"]["beyond"]) for k in ("normal", "history", "mawja"))],
            [f"{i['mawja']['count']['expected']:.0f}", *(str(i[k]["count"]["beyond"]) for k in ("normal", "history", "mawja"))],
            ["", *(str(m[k]["count_ok"]) for k in ("normal", "history", "mawja"))], [pct(0.01), *(pct(m[k]["again"]) for k in ("normal", "history", "mawja"))]]
    return "\n".join([head, "|---|---|---|---|---|"] + [f"| {n} | {a} | {b} | {c} | **{d}** |" for n, (a, b, c, d) in zip(label, rows, strict=True)])


def write() -> None:
    (ROOT / "docs" / "results.md").write_text(results())
    for name, french in (("README.md", False), ("README.fr.md", True)):
        f = ROOT / name
        new = readme_table(french)
        f.write_text(re.sub(r"(<!-- results -->\n).*?(\n<!-- /results -->)", lambda k, new=new: k[1] + new + k[2], f.read_text(), flags=re.S))
