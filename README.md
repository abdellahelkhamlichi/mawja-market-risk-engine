# MAWJA

**[Interactive page](https://abdellahelkhamlichi.github.io/mawja-market-risk-engine/)** · [Français](README.fr.md) · [Results](docs/results.md) · [Protocol](docs/protocol.md) · [Live record](live/README.md)

Each evening, MAWJA says how much a portfolio can lose tomorrow. Then it counts how often it was wrong, and publishes the count.

*Mawja* is a wave in Arabic. A limit of loss is a sea wall: too low, the waves pass over it; too high, the money it holds is lost for everything else. Most
risk reports show the wall. This one shows what passed over it.

<!-- results -->
| | Expected | Bell curve | 500 days replayed | **MAWJA** |
|---|---|---|---|---|
| World mix, days beyond the limit | 34 | 65 | 41 | **33** |
| Casablanca (MASI), days beyond | 52 | 101 | 71 | **57** |
| World indices where the count is right, of 30 |  | 0 | 12 | **27** |
| Chance of a second day beyond, the day after | 1% | 5% | 11% | **1%** |
<!-- /results -->

The limit is the VaR at 99%: one day in a hundred should pass it. The method was chosen on the years before 2013 and frozen in Git. The years 2013 to 2026, Casablanca
and the other markets were opened once. **Five expectations out of fourteen failed; [each one is explained](docs/results.md).**

What came out of it:

- **A right count can hide a bad forecast.** On eight shares of Casablanca, the number of days beyond was perfect, 35 for 34 expected, and the limit was almost twice too
  high. A share that did not move for months had broken the model. It was corrected, and tested again on portfolios never opened.
- **One year of backtest proves little.** A limit 10% too low is caught one time in ten after a year, eight times in ten after thirteen.
- **A mix optimised to lose little looks safer than it is.** It passed its own limit 56 times instead of 34.
- **Newspapers add nothing** to prices and the VIX when forecasting tomorrow's volatility.

## Try it

```bash
pip install -e .
mawja tonight                                              # an invented market, no download
mawja tonight prices.csv --weights "ATW=0.5,IAM=0.5" --value 200000 --note note.pdf --language fr
mawja serve                                                # API on http://localhost:8000/docs
```

`prices.csv` holds dates in the first column, then one column of prices per position; 251 days at least, 1,000 if possible. Two examples of the one-page note:
[world mix](docs/examples/note_en.pdf), [Casablanca, in French](docs/examples/note_fr.pdf). Or `docker compose up`, then http://localhost:8080 for the page.

| Route | What it does |
|---|---|
| `POST /v1/markets` | Send a CSV of prices |
| `POST /v1/risk` | VaR and expected shortfall of tomorrow, share of each position, last 250 days, reasons to doubt |
| `POST /v1/stress` | Past crises on the portfolio of tonight, a shock of your choice, and the most likely way to lose a given amount |
| `POST /v1/rebalance` | The smallest trade that brings the risk under a ceiling |
| `GET /v1/backtest/{market}/{method}` | Forecast and loss of each day, with the tests |
| `GET /v1/regime/{market}` | Calm or rough, with what is known tonight |
| `POST /v1/note` | The one-page PDF note |

## How it works

```mermaid
flowchart LR
  P[Prices] --> V[Volatility of each position, GARCH with leverage]
  V --> C[Correlations of tonight]
  C --> S[1,000 past days replayed with the volatility and correlations of tonight]
  S --> E[Pareto law for the worst tenth]
  E --> R[VaR, ES, share of each position]
  S --> A[Smallest trade under a ceiling]
  R --> B[Backtest: count, bunching, size, score]
```

- `models/` holds eight methods, from the simplest to the main one, written here and checked against the `arch` package and against simulated markets of known risk.
- `backtest/` holds the tests: Kupiec, Christoffersen, Basel zones, Acerbi and Szekely, the score of Fissler and Ziegel, Diebold and Mariano, the model confidence set.
- `stress/` replays crises, spreads a shock to the other positions, and searches the least surprising way to lose a given amount.
- `portfolio/` holds the hidden Markov model and the linear programme that limits the expected shortfall.
- `live.py` writes, every evening, the forecast for the next session of Casablanca before it takes place. A test checks that a line is never rewritten.
- `study/` rebuilds every published number.

## Rebuild the results

```bash
pip install -e ".[dev]"
mawja fetch            # 120 files, 71 MB, each checked against its SHA-256
mawja study            # about 25 minutes on two cores: a new run, compared with the evidence
mawja docs && mawja page
pytest
```

The files of `artifacts/evidence` were written once and are not written again. The two parts corrected after the first test come out different, as they should; to see the
first results come out again, use the version of the time:

```bash
git checkout 7c93b61
python -c "from mawja import source; from mawja.study import pipeline; source.fetch(); pipeline.run('test')"
```

The tests need no download and no network.

## Limits

- One day ahead, positions held, no options, no short positions, no liquidity cost.
- The limit is too low for shares that rarely trade: 1.4% of the days beyond instead of 1%. The program says so when it sees one.
- After a very bad day, a second one is a little more frequent than it should be on the American portfolios. It is not on the 30 world indices.
- In the largest crisis of the test, February and March 2020, the best stress test was still too low: 13.5% announced, 18.1% lost.
- Prices come from public copies, pinned here; the originals belong to their owners. Casablanca prices are not corrected for dividends.
- This is a measure of risk. It is not advice to buy or sell.

## Sources

Fund prices: Yahoo Finance, from [Alts-ETL-Analytics-Project](https://github.com/MosesRahnama/Alts-ETL-Analytics-Project) and
[a second copy](https://github.com/Akhairnar313/NLA-based-Quant-Toolkit-Yield-Curves-Portfolio-Risk). Casablanca: [bourse-officielle](https://github.com/elouaragli/bourse-officielle),
[moroccan-stock-market-project](https://github.com/leader3348/moroccan-stock-market-project), [masi_quant_risk_engine](https://github.com/mehdiess44/masi_quant_risk_engine).
World indices: Oxford-Man Institute realized library. News: [Buckman, Shapiro, Sudhof and Wilson, 2020](https://github.com/zhoudanxie/sentiment-and-uncertainty-about-regulation).
Files are downloaded from their source and are not redistributed here. Code under the MIT licence.

Abdellah El Khamlichi
