"""HTTP service. Send prices, get the risk of tomorrow, stress tests, a backtest, and the smallest trade that respects a ceiling."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Annotated, Literal

from fastapi import FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

from mawja import __version__, service
from mawja.backtest import tests
from mawja.models import methods


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.desk = service.Desk()
    service.risk(app.state.desk.get("sample"), check=False)          # compiles the numerical code before the first request
    yield


app = FastAPI(title="MAWJA", version=__version__, lifespan=lifespan,
              description="Says each evening how much a portfolio can lose tomorrow. A measure of risk, not advice to buy or sell.")


@app.exception_handler(service.Refusal)
async def refused(_: Request, error: service.Refusal) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status_code=404 if str(error).startswith("unknown market") else 422)


Share = Annotated[float, Field(ge=0, le=1)]


class Portfolio(BaseModel):
    market: str = Field("sample", description="`sample`, `world`, `casablanca`, or the id given by POST /v1/markets")
    weights: dict[str, float] | None = Field(None, description="Share of each position. Left out: the default mix of the market")


class Risk(Portfolio):
    value: float = Field(1_000_000, gt=0, description="Value of the portfolio, in any currency")
    check: bool = Field(True, description="Replay the last 250 days and count those beyond the VaR")


class Stress(Portfolio):
    shock: dict[str, float] | None = Field(None, examples=[{"SHARES": -0.30}])
    days: int = Field(20, ge=1, le=120)
    loss: float = Field(0.10, gt=0, lt=1, description="For the reverse test")


class Ceiling(Portfolio):
    ceiling: float = Field(gt=0, lt=1, description="Largest ES accepted for a day, as a share of the value")
    low: Share = 0.0
    high: Share = 1.0
    trade: Share = 1.0


def desk(request: Request) -> service.Desk:
    return request.app.state.desk


@app.get("/health")
def health(request: Request) -> dict:
    return {"status": "ok", "version": __version__, "markets": desk(request).names()}


@app.post("/v1/markets", status_code=201)
def send(request: Request, file: Annotated[UploadFile, File(description="CSV: dates in the first column, then one column of prices per position")]) -> dict:
    d = desk(request)
    key = d.add(file.file.read(service.MOST_BYTES + 1), file.filename or "prices")
    m = d.get(key)
    return {"id": key, "positions": list(m.returns.columns), "days": len(m.returns), "first": str(m.returns.index[0].date()),
            "last": str(m.returns.index[-1].date()), "remarks": m.remarks}


@app.post("/v1/risk")
def risk(request: Request, body: Risk) -> dict:
    return service.risk(desk(request).get(body.market), body.weights, body.value, body.check)


@app.post("/v1/stress")
def stress(request: Request, body: Stress) -> dict:
    return service.stress(desk(request).get(body.market), body.weights, body.shock, body.days, body.loss)


@app.post("/v1/rebalance")
def rebalance(request: Request, body: Ceiling) -> dict:
    return service.rebalance(desk(request).get(body.market), body.weights, body.ceiling, body.low, body.high, body.trade)


@app.get("/v1/backtest/{market}/{method}")
def backtest(request: Request, market: str, method: Literal[tuple(methods.METHODS)], days: Annotated[int, Query(ge=50, le=1000)] = 250) -> dict:
    m = desk(request).get(market)
    d = service.last_year(m, m.weights, method, days)
    if d.empty:
        raise HTTPException(422, "this method needs several positions")
    b = (d["loss"] > d["var99"]).to_numpy()
    return {"market": m.name, "method": method, "count": tests.count(b, 0.99), "order": tests.order(b),
            "days": [{"day": str(x.day.date()), "loss": round(x.loss, 6), "var99": round(x.var99, 6), "es975": round(x.es975, 6)} for x in d.itertuples()]}


@app.get("/v1/regime/{market}")
def weather(request: Request, market: str) -> dict:
    return service.weather(desk(request).get(market))


@app.post("/v1/note")
def note(request: Request, body: Risk, language: Literal["en", "fr"] = "en") -> Response:
    from mawja.report import make

    return Response(make(desk(request).get(body.market), body.weights, body.value, language), media_type="application/pdf")
