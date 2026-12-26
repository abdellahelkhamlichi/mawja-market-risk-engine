"""A record that cannot be rewritten: each evening, the forecast for the next session of Casablanca is added before that session takes place.

Prices come from a public repository that copies the official closing prices every evening. A line is never changed once written, except to fill in
the loss when it is known. The commits of the repository give the hour of each line.
"""

from __future__ import annotations

import csv
import io
import urllib.error
import urllib.request
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pandas as pd

from mawja import data, source
from mawja.config import ROOT
from mawja.models import methods

LATEST = "https://raw.githubusercontent.com/elouaragli/bourse-officielle/main/data/officiel/historique"
LEDGER = ROOT / "live" / "casablanca.csv"
FIELDS = ["written", "after", "portfolio", "var99", "es975", "session", "loss", "beyond"]
NAMES = {"casablanca": "eight shares", "many": "twenty other shares"}


def _session(day: date) -> pd.DataFrame | None:
    """Closing prices of one session, or nothing when there was none."""
    try:
        with urllib.request.urlopen(f"{LATEST}/cours_{day}.csv", timeout=60) as r:
            d = pd.read_csv(io.BytesIO(r.read())).set_index("ticker")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise
    return d if str(d["date_seance"].iloc[0]) == str(day) else None


def follow(last: pd.Series, sessions: dict[date, pd.DataFrame]) -> pd.DataFrame:
    """Returns of each session after the one that closed at the prices `last`.

    The exchange gives a reference price, already corrected for splits and dividends, and the return is taken from it.
    If the reference prices are not the last ones known, a session is missing in between: the returns of that day are left empty.
    """
    rows = {}
    for day in sorted(sessions):
        d = sessions[day].reindex(last.index)
        price, before = pd.to_numeric(d["cours"], errors="coerce"), pd.to_numeric(d["reference"], errors="coerce")
        whole = ((before / last - 1).abs() < 1e-4).mean() >= 0.8
        rows[pd.Timestamp(day)] = (price / before - 1).fillna(0) if whole else pd.Series(float("nan"), last.index)
        last = price.fillna(last)
    return pd.DataFrame(rows).T


def returns_today(until: date | None = None) -> dict[str, tuple[pd.DataFrame, pd.Series]]:
    """The two portfolios of Casablanca, up to the last session published."""
    source.fetch(["masi_long", "casablanca_long", "casablanca_official"])
    first, until = data.masi().index[-1].date() + timedelta(days=1), until or datetime.now(UTC).date()
    days = [first + timedelta(days=i) for i in range((until - first).days + 1)]
    sessions = {d: x for d in days if d.weekday() < 5 and (x := _session(d)) is not None}
    out = {}
    for key, name in NAMES.items():
        old = data.returns(key)
        new = follow(pd.Series({t: data.official(t).iloc[-1] for t in old.columns}), sessions)
        out[name] = (pd.concat([old, new]) if len(new) else old, data.weights(key))
    return out


def read(ledger: Path = LEDGER) -> list[dict]:
    if not ledger.exists():
        return []
    with open(ledger) as f:
        return list(csv.DictReader(f))


def update(markets: dict[str, tuple[pd.DataFrame, pd.Series]], ledger: Path = LEDGER, now: datetime | None = None) -> int:
    """Fill in the losses now known, then add tonight's forecast. Returns how many lines were added."""
    rows, now = read(ledger), now or datetime.now(UTC)
    added = 0
    for name, (r, w) in markets.items():
        p = pd.Series(r.to_numpy(float) @ w.reindex(r.columns).to_numpy(float), r.index)
        for row in rows:
            if row["portfolio"] == name and not row["session"]:
                later = p.index[p.index > pd.Timestamp(row["after"])]
                if len(later):
                    loss = -float(p[later[0]])
                    known = loss == loss                     # not a number when a session is missing in between
                    row |= {"session": str(later[0].date()), "loss": f"{loss:.6f}" if known else "unknown",
                            "beyond": ("yes" if loss > float(row["var99"]) else "no") if known else ""}
        last = str(r.index[-1].date())
        if any(row["portfolio"] == name and row["after"] >= last for row in rows):
            continue
        x = r.dropna().to_numpy(float)[-methods.WINDOW:]
        v = w.reindex(r.columns).to_numpy(float)
        said = methods.tonight(x, v, methods.estimate(x, v, {"mawja"}), {"mawja"})["mawja"]
        rows.append({"written": now.strftime("%Y-%m-%dT%H:%MZ"), "after": last, "portfolio": name, "var99": f"{said[0.99][0]:.6f}",
                     "es975": f"{said[0.975][1]:.6f}", "session": "", "loss": "", "beyond": ""})
        added += 1
    ledger.parent.mkdir(parents=True, exist_ok=True)
    with open(ledger, "w", newline="") as f:
        out = csv.DictWriter(f, FIELDS, lineterminator="\n")
        out.writeheader()
        out.writerows(rows)
    return added


def page(ledger: Path = LEDGER) -> None:
    """live/README.md: the last lines and the count so far."""
    rows = read(ledger)
    known = [r for r in rows if r["beyond"]]
    names = list(dict.fromkeys(r["portfolio"] for r in rows))
    lines = ["# Live record, Casablanca", "",
             "Each evening, the forecast for the next session is written here before it takes place.",
             "The history of the commits shows the hour of each line.", "",
             "| Portfolio | Sessions judged | Beyond the VaR | Expected |", "|---|---|---|---|"]
    for n in names:
        k = [r for r in known if r["portfolio"] == n]
        lines.append(f"| {n} | {len(k)} | {sum(r['beyond'] == 'yes' for r in k)} | {len(k) / 100:.1f} |")
    lines += ["", "| After the session of | Portfolio | VaR 99% | ES 97.5% | Next session | Loss | Beyond |", "|---|---|---|---|---|---|---|"]
    for r in rows[::-1][:20]:
        loss = "waiting" if not r["loss"] else "unknown" if r["loss"] == "unknown" else f"{float(r['loss']):.2%}"
        said = f"{float(r['var99']):.2%} | {float(r['es975']):.2%}"
        lines.append(f"| {r['after']} | {r['portfolio']} | {said} | {r['session'] or 'waiting'} | {loss} | {r['beyond']} |")
    lines += ["", "Prices: [elouaragli/bourse-officielle](https://github.com/elouaragli/bourse-officielle), a public copy of the official closing prices.",
              "Equal weights. A measure of risk, not advice to buy or sell.", ""]
    ledger.with_name("README.md").write_text("\n".join(lines))
