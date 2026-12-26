"""Command line: mawja --help"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

app = typer.Typer(add_completion=False, no_args_is_help=True, help="Says each evening how much a portfolio can lose tomorrow.")


@app.command()
def tonight(prices: Annotated[Path | None, typer.Argument(help="CSV: dates, then one column of prices per position. Left out: the invented market")] = None,
            market: Annotated[str, typer.Option(help="sample, world or casablanca")] = "sample",
            weights: Annotated[str, typer.Option(help='For example "SPY=0.6,TLT=0.4"')] = "", value: float = 1_000_000,
            note: Annotated[Path | None, typer.Option(help="Write the one-page PDF note here")] = None, language: str = "en") -> None:
    """Risk of the next day for a portfolio."""
    from mawja import service

    desk = service.Desk()
    try:
        m = desk.get(desk.add(prices.read_bytes(), prices.stem) if prices else market)
        given = {k.strip(): float(v) for k, v in (p.split("=") for p in weights.split(",") if p)} or None
        r = service.risk(m, given, value)
    except service.Refusal as e:
        typer.echo(f"refused: {e}", err=True)
        raise typer.Exit(1) from e
    typer.echo(f"{m.name}, after {r['last_day']}{'  (invented prices)' if r['invented'] else ''}")
    typer.echo(f"VaR 99%    {r['var99']:7.2%}  {r['var99_money']:>14,.0f}")
    typer.echo(f"ES 97.5%   {r['es975']:7.2%}  {r['es975_money']:>14,.0f}")
    for p in r["positions"][:12]:
        typer.echo(f"  {p['name']:14} weight {p['weight']:6.1%}   share of the risk {p['share_of_risk']:6.1%}")
    y = r["last_year"]
    typer.echo(f"last {y['days']} days: {y['beyond']} beyond the VaR, light {y['light']}")
    for d in [x["en"] for x in r["doubts"]] + r["remarks"]:
        typer.echo(f"LOOK TWICE  {d}")
    if note:
        from mawja.report import make

        note.write_bytes(make(m, given, value, language))
        typer.echo(f"note written to {note}")


@app.command()
def fetch() -> None:
    """Download the prices of the study (71 MB) and check their fingerprints."""
    from mawja.source import fetch as get

    typer.echo(f"{get()} files, all as in the study")


@app.command()
def study(part: Annotated[str, typer.Argument(help="design, test, corrected, second or all")] = "all") -> None:
    """Run the study again, about 25 minutes on two cores, and compare it with the evidence."""
    from mawja.study import pipeline

    for p in ("design", "test", "corrected", "second") if part == "all" else (part,):
        typer.echo(p)
        pipeline.run(p, typer.echo)
        for r in pipeline.compare(p):
            word = "same" if r["same"] else "different, corrected since" if r["corrected_since"] else "DIFFERENT"
            typer.echo(f"  {word}  {r['file']}  (largest gap {r['gap']:.2g})")


@app.command()
def docs() -> None:
    """Write docs/results.md and the tables of the README files."""
    from mawja.study.report import write

    write()


@app.command()
def page(out: Path = Path("site/index.html")) -> None:
    """Build the public page."""
    from mawja.site.build import build

    typer.echo(f"{build(out) / 1e3:.0f} kB written to {out}")


@app.command()
def live() -> None:
    """Judge the forecasts of the past evenings, then write the one for the next session of Casablanca."""
    from mawja import live as record

    typer.echo(f"{record.update(record.returns_today())} lines added")
    record.page()


@app.command()
def serve(host: str = "127.0.0.1", port: int = 8000) -> None:
    """HTTP service, with its documentation on /docs."""
    import uvicorn

    uvicorn.run("mawja.api.main:app", host=host, port=port)
