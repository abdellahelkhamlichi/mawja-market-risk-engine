"""The evening note: one page, in English or French."""

from __future__ import annotations

import io
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.graphics.shapes import Drawing, Line, PolyLine, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from mawja import service

INK, SOFT, LINE, SEA, WALL, OVER = (colors.HexColor(c) for c in ("#16222e", "#5b6875", "#cfd8de", "#8fc4dc", "#16222e", "#b3126b"))
T = {
    "title": ("Risk of the next day", "Risque du prochain jour"),
    "after": ("After the close of {day}. Value of the portfolio: {value}.", "Après la clôture du {day}. Valeur du portefeuille : {value}."),
    "main": ("Ninety-nine days out of a hundred, the loss should stay below", "Quatre-vingt-dix-neuf jours sur cent, la perte devrait rester sous"),
    "es": ("On the worst days, two or three in a hundred, it would be {es} on average ({pct}).",
           "Les pires jours, deux ou trois sur cent, elle serait en moyenne de {es} ({pct})."),
    "year": ("The last {n} days: loss of each day, and the limit announced the evening before. {k} days passed it, {x} expected.",
             "Les {n} derniers jours : perte de chaque jour et limite annoncée la veille. {k} jours l'ont dépassée, pour {x} attendus."),
    "from": ("Where the risk comes from", "D'où vient le risque"), "weight": ("Weight", "Poids"), "part": ("Share of the risk", "Part du risque"),
    "past": ("If a past crisis came back, with the portfolio of tonight", "Si une crise passée revenait, avec le portefeuille de ce soir"),
    "worst": ("Worst 20 days in the file", "Pires 20 jours du fichier"),
    "way": ("The most likely way to lose 10% in 20 days", "La façon la plus probable de perdre 10 % en 20 jours"),
    "doubt": ("Look at the number twice", "À regarder deux fois"), "none": ("No reason to doubt was found.", "Aucune raison de douter n'a été trouvée."),
    "invented": ("INVENTED MARKET: these are not real prices.", "MARCHÉ INVENTÉ : ce ne sont pas de vrais cours."),
    "foot": ("VaR at 99% and expected shortfall at 97.5% for one day, computed from past prices. A measure of risk, not a forecast of gain, and not advice "
             "to buy or sell. Losses can go far beyond these numbers.",
             "VaR à 99 % et perte moyenne au-delà (ES) à 97,5 % sur un jour, calculées à partir des cours passés. C'est une mesure de risque, pas une "
             "prévision de gain ni un conseil d'achat ou de vente. Les pertes peuvent aller bien au-delà."),
}
NAMES_FR = {"World mix": "portefeuille mondial", "Casablanca, eight shares": "Casablanca, huit actions", "Invented market": "marché inventé"}
CRISES_FR = {"2008": "Chute de Lehman Brothers", "2020": "Début de la pandémie", "2022": "Hausse des taux", "2025": "Droits de douane"}


def _fonts() -> tuple[str, str]:
    for folder in ("/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/dejavu", "/usr/share/fonts/TTF"):
        plain, bold = Path(folder, "DejaVuSans.ttf"), Path(folder, "DejaVuSans-Bold.ttf")
        if plain.exists() and bold.exists():
            pdfmetrics.registerFont(TTFont("Body", str(plain)))
            pdfmetrics.registerFont(TTFont("Strong", str(bold)))
            return "Body", "Strong"
    return "Helvetica", "Helvetica-Bold"


def _sea(year, width: float, font: str, french: bool) -> Drawing:
    """Losses upwards, in blue; the limit of each day in black; days beyond in magenta."""
    height = 58 * mm
    d = Drawing(width, height)
    top = max(year["loss"].max(), year["var99"].max()) * 1.08
    left, floor = 11 * mm, 5 * mm
    step = (width - left) / len(year)
    up = (height - floor - 2 * mm) / top
    tick = next(t for t in (0.0025, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2) if top / t <= 5)
    k = 0
    while k * tick <= top:
        y = floor + k * tick * up
        d.add(Line(left, y, width, y, strokeColor=LINE, strokeWidth=0.4))
        text = f"{k * tick * 100:.4g}"
        text = text.replace(".", ",") + " %" if french else text + "%"
        d.add(String(left - 3, y - 2, text, fontName=font, fontSize=6, fillColor=SOFT, textAnchor="end"))
        k += 1
    for i, x in enumerate(year.itertuples()):
        if x.loss > 0:
            d.add(Rect(left + i * step, floor, step * 0.9, x.loss * up, fillColor=OVER if x.loss > x.var99 else SEA, strokeColor=None))
    points = [v for i, x in enumerate(year.itertuples()) for v in (left + (i + 0.5) * step, floor + x.var99 * up)]
    d.add(PolyLine(points, strokeColor=WALL, strokeWidth=0.9))
    for i in range(0, len(year), max(1, len(year) // 5)):
        d.add(String(left + i * step, 0, str(year["day"].iloc[i].date())[:7], fontName=font, fontSize=6, fillColor=SOFT))
    return d


def make(m: service.Market, weights: dict[str, float] | None = None, value: float = 1_000_000, language: str = "fr") -> bytes:
    plain, bold = _fonts()
    fr = language == "fr"
    i = int(fr)

    def pct(x: float, digits: int = 2) -> str:
        text = f"{x * 100:.{digits}f}".replace("-0.0", "0.0") if digits else f"{x * 100 + 0.0:.0f}".replace("-0", "0")
        return text.replace(".", ",").replace("-", "\u2212") + "\u202f%" if fr else text.replace("-", "\u2212") + "%"

    def money(x: float) -> str:
        return f"{x:,.0f}".replace(",", "\u202f" if fr else ",")

    r = service.risk(m, weights, value)
    s = service.stress(m, weights)
    year = service.last_year(m, service.weights_of(m, weights))

    def style(name, size=9.0, colour=INK, font=plain, **more):
        return ParagraphStyle(name, fontName=font, fontSize=size, leading=size * 1.42, textColor=colour, **more)

    body, soft, head = style("body", 9.2), style("soft", 7.4, SOFT), style("head", 10.6, INK, bold, spaceBefore=8, spaceAfter=3)
    cell, right = style("cell", 8.4), style("right", 8.4, alignment=TA_RIGHT)
    name = NAMES_FR.get(m.name, m.name) if fr else m.name
    flow: list = [Paragraph(T["title"][i] + (" : " if fr else ": ") + escape(name), style("title", 16, INK, bold)), Spacer(1, 3),
                  Paragraph(T["after"][i].format(day=r["last_day"], value=money(value)), soft)]
    if r["invented"]:
        flow.append(Paragraph(T["invented"][i], style("inv", 8.6, OVER, bold)))
    big = f"{money(r['var99_money'])} &nbsp;<font size=\"13\">({pct(r['var99'])})</font>"
    flow += [Spacer(1, 7), Paragraph(T["main"][i], body), Paragraph(big, style("big", 25, INK, bold)), Spacer(1, 2),
             Paragraph(T["es"][i].format(es=money(r["es975_money"]), pct=pct(r["es975"])), body), Spacer(1, 7)]
    width = A4[0] - 36 * mm - 12
    beyond = int((year["loss"] > year["var99"]).sum())
    x = f"{len(year) / 100:.1f}"
    flow += [_sea(year, width, plain, fr), Spacer(1, 3), Paragraph(T["year"][i].format(n=len(year), k=beyond, x=x.replace(".", ",") if fr else x), soft)]

    def table(rows: list, widths: list) -> Table:
        t = Table(rows, colWidths=widths, hAlign="LEFT")
        t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.3, LINE), ("TOPPADDING", (0, 0), (-1, -1), 1.6), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.6),
                               ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 2), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        return t

    lines = [["", Paragraph(T["weight"][i], right), Paragraph(T["part"][i], right)]]
    for p in r["positions"][:10]:
        whole = abs(p["weight"] * 100 - round(p["weight"] * 100)) < 1e-6
        lines.append([Paragraph(escape(p["name"]), cell), Paragraph(pct(p["weight"], 0 if whole else 1), right), Paragraph(pct(p["share_of_risk"], 0), right)])
    left = [Paragraph(T["from"][i], head), table(lines, [34 * mm, 18 * mm, 28 * mm])]
    rows = [[Paragraph(f"{p['crisis']} · {CRISES_FR[p['crisis']] if fr else p['what']}", cell), Paragraph(pct(p["gain"], 1), right)] for p in s["past"]]
    if not rows and s["worst"]:
        rows = [[Paragraph(f"{T['worst'][i]}, {s['worst'][0]['first'][:10]}", cell), Paragraph(pct(s["worst"][0]["gain"], 1), right)]]
    moves = sorted(s["reverse"]["moves"].items(), key=lambda v: v[1])
    way = ", ".join(f"{escape(k)} {pct(v, 0)}" for k, v in moves if abs(v) >= 0.02)
    side = [Paragraph(T["past"][i], head), table(rows, [60 * mm, 20 * mm]), Paragraph(T["way"][i], head), Paragraph(way + ".", cell)]
    both = Table([[left, side]], colWidths=[width / 2 + 2 * mm, width / 2 - 2 * mm])
    both.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    flow += [both, Paragraph(T["doubt"][i], head)]
    why = [d[language] for d in r["doubts"]] + ([] if fr else r["remarks"])
    flow += [Paragraph("• " + escape(w), body) for w in why] or [Paragraph(T["none"][i], body)]
    flow += [Spacer(1, 8), Paragraph(T["foot"][i], soft)]
    out = io.BytesIO()
    SimpleDocTemplate(out, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=15 * mm, bottomMargin=13 * mm, title=T["title"][i],
                      author="MAWJA").build(flow)
    return out.getvalue()
