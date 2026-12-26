"""What a risk desk asks for in the evening, for any table of prices."""

from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from mawja import data, sample
from mawja.backtest import tests
from mawja.models import garch, methods, tails
from mawja.portfolio import allocate, regime
from mawja.source import path
from mawja.stress import scenarios as S

MOST_BYTES = 20_000_000


class Refusal(ValueError):
    """The request cannot be answered, and the sentence says why."""


@dataclass
class Market:
    name: str
    returns: pd.DataFrame
    weights: pd.Series
    invented: bool = False
    remarks: list[str] = field(default_factory=list)


def read_prices(content: bytes) -> tuple[pd.DataFrame, list[str]]:
    """A CSV file: dates in the first column, then one column of prices per position."""
    if len(content) > MOST_BYTES:
        raise Refusal("the file is larger than 20 MB")
    try:
        d = pd.read_csv(io.BytesIO(content))
        d.index = pd.to_datetime(d.iloc[:, 0].astype(str), format="ISO8601")
        d = d.iloc[:, 1:].astype(float)
    except (ValueError, TypeError, pd.errors.ParserError, pd.errors.EmptyDataError, IndexError, UnicodeDecodeError) as e:
        raise Refusal("the file must be a CSV with dates (2026-12-18) in the first column and numbers in the others") from e
    if d.shape[1] == 0 or d.shape[1] > 60:
        raise Refusal("between 1 and 60 positions are expected")
    remarks = []
    if d.index.duplicated().any():
        raise Refusal(f"two rows have the same date: {d.index[d.index.duplicated()][0].date()}")
    d = d.sort_index()
    if (d <= 0).any().any() or np.isinf(d.to_numpy()).any():
        raise Refusal("a price must be a number above zero")
    holes = d.isna().sum()
    d = d.ffill().dropna()
    if len(d) <= methods.LEAST:
        raise Refusal(f"{len(d)} full days of prices; at least {methods.LEAST + 1} are needed")
    if holes.any():
        remarks.append("Missing prices were replaced by the last one known: " + ", ".join(f"{k} {int(v)}" for k, v in holes[holes > 0].items()) + ".")
    big = d.pct_change().abs().stack()
    for (day, name), v in big[big > 0.25].items():
        remarks.append(f"{name} moves by {v:.0%} on {day.date()}. If it is a split, correct the prices first.")
    return d, remarks


class Desk:
    """Markets known by name: `sample` always, `world` and `casablanca` after `mawja fetch`, and those that were sent."""

    def __init__(self) -> None:
        self.sent: dict[str, Market] = {}

    def names(self) -> list[str]:
        ready = path("etf_witness", "prices.csv").exists() and path("casablanca_official", "MASI_historique.csv").exists()
        return ["sample", *(["world", "casablanca"] if ready else []), *self.sent]

    def add(self, content: bytes, name: str) -> str:
        prices, remarks = read_prices(content)
        key = hashlib.sha256(content).hexdigest()[:12]
        n = prices.shape[1]
        if len(self.sent) >= 50 and key not in self.sent:
            self.sent.pop(next(iter(self.sent)))
        self.sent[key] = Market(name[:80], prices.pct_change().iloc[1:], pd.Series(1 / n, prices.columns), remarks=remarks)
        return key

    def get(self, key: str) -> Market:
        if key in self.sent:
            return self.sent[key]
        if key == "sample":
            return Market("Invented market", sample.prices().pct_change().iloc[1:], pd.Series(sample.WEIGHTS), invented=True)
        if key in self.names():
            return Market({"world": "World mix", "casablanca": "Casablanca, eight shares"}[key], data.returns(key), data.weights(key))
        raise Refusal(f"unknown market: {key}")


def weights_of(m: Market, given: dict[str, float] | None) -> pd.Series:
    if not given:
        return m.weights
    unknown = sorted(set(given) - set(m.returns.columns))
    if unknown:
        raise Refusal(f"positions without prices: {', '.join(unknown)}")
    w = pd.Series(given, dtype=float).reindex(m.returns.columns).fillna(0)
    if not np.isfinite(w).all() or abs(w).sum() == 0:
        raise Refusal("the weights must be numbers, and not all zero")
    if (w < 0).any():
        raise Refusal("a negative weight: short positions are out of scope")
    return w / w.sum()


@dataclass
class Evening:
    """The state of a market tonight: parameters, scenarios for tomorrow, forecasts of every method."""
    market: Market
    w: pd.Series
    moves: np.ndarray
    said: dict[str, dict]
    cov: pd.DataFrame

    @classmethod
    def of(cls, m: Market, given: dict[str, float] | None = None) -> Evening:
        w = weights_of(m, given)
        r = m.returns.to_numpy(float)[-methods.WINDOW:]
        x = w.to_numpy()
        f = methods.estimate(r, x, set(methods.METHODS))
        said = methods.tonight(r, x, f, set(methods.METHODS))
        if r.shape[1] == 1:
            s = np.sqrt(garch.variances(r[:, 0], f.portfolio_n))
            moves = (r[:, 0] / s[:-1] * s[-1])[:, None]
            cov = np.array([[s[-1] ** 2]])
        else:
            moves = methods.scenarios(r, f)
            z, s = methods.shocks(r, f.assets)
            cov = methods.dependence.path(z, *f.ties)[-1] * np.outer(s[-1], s[-1])
        return cls(m, w, moves, said, pd.DataFrame(cov, m.returns.columns, m.returns.columns))


def last_year(m: Market, w: pd.Series, method: str = "mawja", days: int = 250) -> pd.DataFrame:
    days = min(days, len(m.returns) - methods.LEAST)
    if days < 1:
        raise Refusal("not enough days for a backtest")
    at = m.returns.index[-days:]
    return methods.replay(m.returns, w, str(at[0].date()), str(at[-1].date()), [method])


def risk(m: Market, given: dict[str, float] | None = None, value: float = 1_000_000, check: bool = True) -> dict:
    """Tomorrow's VaR and ES, where they come from, and the reasons to doubt them."""
    e = Evening.of(m, given)
    main = e.said["mawja"]
    parts = allocate.contributions(e.moves, e.w.to_numpy())
    parts = parts / parts.sum() * main[0.975][1]
    out = {
        "market": m.name, "invented": m.invented, "last_day": str(m.returns.index[-1].date()), "days": len(m.returns), "value": value,
        "var99": main[0.99][0], "es975": main[0.975][1], "var99_money": main[0.99][0] * value, "es975_money": main[0.975][1] * value,
        "volatility_per_year": main["sigma"] * 252**0.5,
        "methods": {k: {"var99": v[0.99][0], "es975": v[0.975][1]} for k, v in e.said.items()},
        "positions": [{"name": n, "weight": float(e.w[n]), "es_part": float(p), "share_of_risk": float(p / main[0.975][1])}
                      for n, p in sorted(zip(e.w.index, parts, strict=True), key=lambda x: -x[1])],
        "remarks": list(m.remarks),
    }
    if check:
        y = last_year(m, e.w)
        beyond = (y["loss"] > y["var99"]).to_numpy()
        n = int(beyond.sum())
        out["last_year"] = {"days": len(y), "beyond": n, "light": "green" if n <= 4 else "orange" if n < 10 else "red", "multiplier": tests.multiplier(n)}
        out["yesterday_beyond"] = bool(beyond[-1])
    out["doubts"] = doubts(m, e, out)
    return out


REASONS = {
    "short": ("Only {days} days of prices; the study used 1,000 when it could.",
              "Seulement {days} jours de cours ; l'étude en utilisait 1 000 quand elle le pouvait."),
    "disagree": ("Two methods disagree: ES of {a} from the positions, {b} from the portfolio as a whole.",
                 "Deux méthodes ne sont pas d'accord : ES de {a} à partir des positions, {b} à partir du portefeuille entier."),
    "still": ("Often without a move: {names}. In the study, the risk of such positions was announced too low.",
              "Souvent immobiles : {names}. Dans l'étude, le risque de telles positions a été annoncé trop bas."),
    "light": ("{beyond} days beyond the VaR in the last {days}, for {expected} expected.",
              "{beyond} jours au-delà de la VaR sur les {days} derniers, pour {expected} attendus."),
    "last": ("The last day was beyond the VaR.", "Le dernier jour a dépassé la VaR."),
}


def doubts(m: Market, e: Evening, out: dict) -> list[dict]:
    """Reasons to look at the number twice. The second one is what would have shown the defect of the first test."""
    said, why = e.said, []

    def add(code: str, **more) -> None:
        en, fr = REASONS[code]
        why.append({"code": code, "en": en.format(**more), "fr": fr.format(**{k: str(v).replace(".", ",") for k, v in more.items()})})

    if len(m.returns) < methods.WINDOW:
        add("short", days=len(m.returns))
    a, b = said["mawja"][0.975][1], said["filtered"][0.975][1]
    if max(a, b) / min(a, b) > 1.5:
        add("disagree", a=f"{a:.2%}", b=f"{b:.2%}")
    still = (m.returns.iloc[-methods.WINDOW:] == 0).mean()
    quiet = [k for k in still.index if still[k] > 0.25 and e.w[k] > 0]
    if quiet:
        add("still", names=", ".join(quiet))
    year = out.get("last_year")
    if year and year["light"] != "green":
        add("light", beyond=year["beyond"], days=year["days"], expected=year["days"] / 100)
    if out.get("yesterday_beyond"):
        add("last")
    return why


def stress(m: Market, given: dict[str, float] | None = None, shock: dict[str, float] | None = None, days: int = 20, loss: float = 0.10) -> dict:
    """Past crises on the portfolio of tonight, a move of your choice, and the most likely way to lose `loss`."""
    e = Evening.of(m, given)
    out: dict = {"past": [], "worst": []}
    for key, (first, last, what) in S.CRISES.items():
        if not m.invented and m.returns.index[0] <= pd.Timestamp(first) and m.returns.index[-1] >= pd.Timestamp(last):
            g = S.replay(m.returns, e.w, first, last)
            out["past"].append({"crisis": key, "what": what, "first": first, "last": last, "gain": float(g.sum()), "positions": g.round(6).to_dict()})
    if len(m.returns) > days * 3:
        out["worst"] = S.worst(m.returns, e.w, days, 3).astype({"first": str, "last": str}).to_dict("records")
    if shock:
        bad = sorted(set(shock) - set(m.returns.columns))
        if bad:
            raise Refusal(f"positions without prices: {', '.join(bad)}")
        if not all(-1 < v < 5 for v in shock.values()):
            raise Refusal("a move is a share: -0.30 for a fall of 30%")
        driver = max(shock, key=lambda k: abs(shock[k]))
        side = 1 if shock[driver] < 0 else -1                        # for a rise, the days of the largest rises are used
        cov = S.covariance_of_bad_days(m.returns * side, driver)
        move = S.spread(shock, cov)
        g = move * e.w
        wide = 1.645 * S.doubt(list(shock), cov, e.w, days)
        out["shock"] = {"given": shock, "days": days, "gain": float(g.sum()), "low": float(g.sum() - wide), "high": float(g.sum() + wide),
                        "moves": move.round(6).to_dict(), "positions": g.round(6).to_dict()}
    x = S.reverse(e.cov, e.w, loss, days)
    out["reverse"] = {"loss": loss, "days": days, "moves": x["move"].round(6).to_dict(), "volatilities": x["volatilities"],
                      "seen": S.seen(m.returns, e.w, loss, days)}
    return out


def rebalance(m: Market, given: dict[str, float] | None, ceiling: float, low: float = 0.0, high: float = 1.0, trade: float = 1.0) -> dict:
    """The smallest change of the portfolio that brings its ES under a ceiling."""
    e = Evening.of(m, given)
    n = len(e.w)
    if low * n > 1 + 1e-9 or high * n < 1 - 1e-9 or low > high:
        raise Refusal("these limits per position cannot add up to 100%")
    x = e.w.to_numpy()

    def es(v: np.ndarray) -> float:
        return tails.extreme(-(e.moves @ v), 0.975)[1]

    before, new, ok = es(x), x, True
    if before > ceiling or x.min() < low - 1e-9 or x.max() > high + 1e-9:
        aim = ceiling
        for _ in range(4):                       # the programme counts days, the measure adds a law for the worst ones: aim a little lower
            new, ok = allocate.stay_close(e.moves, x, x, aim, 0.975, low, high, trade)
            if not ok or es(new) <= ceiling * 1.0005:
                break
            aim *= ceiling / es(new) * 0.9995
    new = np.where(np.abs(new - x) < 1e-6, x, new)
    ok = ok and es(new) <= ceiling * 1.001
    out = {"es_before": before, "es_after": es(new), "ceiling": ceiling, "reached": bool(ok), "traded": float(np.abs(new - x).sum() / 2),
           "weights": [{"name": k, "before": float(a), "after": float(b)} for k, a, b in zip(e.w.index, x, new, strict=True)]}
    if out["traded"] > 0:
        out["remark"] = ("The new mix was chosen on the scenarios that also measure it, so its risk looks a little lower than it is. "
                         "In the study, the mix with the least ES passed its VaR 56 times instead of 34.")
    return out


def weather(m: Market, given: dict[str, float] | None = None) -> dict:
    """Calm or rough? Read with the days known tonight, nothing else."""
    w = weights_of(m, given)
    x = (m.returns @ w).to_numpy()
    s = regime.fit(x, 3)
    p = regime.known(x, s)[-1]
    return {"last_day": str(m.returns.index[-1].date()), "states": [
        {"volatility_per_year": float(v * 252**0.5), "tonight": float(a), "tomorrow": float(b), "average_stay_days": float(1 / (1 - min(c, 0.9999)))}
        for v, a, b, c in zip(s.sigma, p, p @ s.move, np.diag(s.move), strict=True)]}
