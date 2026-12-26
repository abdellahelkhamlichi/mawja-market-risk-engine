# Results

Written by `mawja docs` from the files of `artifacts/evidence`. The questions, the tests and the expectations were committed first: see [protocol.md](protocol.md).

**VaR 99%** is the loss that should be passed one day in a hundred. **ES 97.5%** is the average loss of the worst days, two and a half in a hundred.
In the tables, a p-value in bold (0.05 or less) means that the test refuses the method.

## 1. First test, 2013 to 2026

| Expectation | Result | |
|---|---|---|
| World mix: the main method passes three tests | 2 of 3. Number p = 0.89, size p = 0.16, bunching p = 0.040 | **no** |
| No day in the red zone | 0% of the days, at worst 7 in 250 days | yes |
| Better score than `history`, and among the best | p = 0.030; best score of the eight | yes |
| `history` and `normal` each fail a test | `history`: bunching. `normal`: 65 days beyond for 34 expected | yes |
| World indices: 85% pass the count, `normal` under half | 27 of 30, and 0 of 30 | yes |
| Casablanca, index and shares: the count is right | 57 for 52 expected, 35 for 34. **The forecast on the shares was bad all the same**, see below | yes |
| Stress test 15% closer, range right 8 times out of 10 | 34% closer, but 21 of 28 in the range | **no** |
| Least ES: worst days 20% smaller, gain for the risk not better | 31% smaller. The gain for the risk is not equal, it is **worse**: 0.43 against 0.82 | **no** |
| News add nothing to prices and the VIX | p = 0.86 | yes |
| Regimes look better with hindsight | gain for the risk 1.08 with hindsight, 0.90 with what was known, 0.82 doing nothing | yes |

7 expectations of 10 hold.

### World mix, 3,377 days

| Method | Beyond the VaR | Expected | Count, p | Bunching, p | Size, p | Days in red | Score | Capital |
|---|---|---|---|---|---|---|---|---|
| history: 500 days replayed | 41 | 34 | 0.226 | **< 0.001** | 0.052 | 5.6% | -4.107 | 14.1% |
| normal: bell curve, RiskMetrics | 65 | 34 | **< 0.001** | **0.001** | **< 0.001** | 3.5% | -4.224 | 11.7% |
| garch_t: GARCH, Student tails | 47 | 34 | **0.031** | **< 0.001** | **0.008** | 2.4% | -4.297 | 12.1% |
| filtered: shocks at today's volatility | 41 | 34 | 0.226 | **0.013** | 0.186 | 0.0% | -4.327 | 12.8% |
| extreme: the same, Pareto tail | 36 | 34 | 0.703 | 0.057 | 0.227 | 0.0% | -4.328 | 12.7% |
| simulated: 20,000 draws, all positions | 45 | 34 | 0.065 | 0.140 | **0.015** | 0.0% | -4.351 | 11.8% |
| scenarios: past days, all positions | 35 | 34 | 0.833 | 0.051 | 0.107 | 0.0% | -4.352 | 12.4% |
| **mawja: scenarios, Pareto tail** | 33 | 34 | 0.894 | **0.040** | 0.160 | 0.0% | -4.353 | 12.6% |

- *Score*: joint loss of Fissler and Ziegel for VaR and ES at 97.5%, lower is better. *Capital*: average amount asked by the Basel rule of the traffic
  lights (60-day average of the VaR, ten days, a multiplier that grows with the days beyond), in share of the portfolio.
- The bell curve says one day in a hundred; it was passed one day in 52.
- `history` has an acceptable number of days beyond, but they come together, and it asks for 13% more capital than the main method.
- The main method is refused by the bunching test (p = 0.040). It has 2 pairs of days in a row: 2013-06-19 and 2013-06-20; 2025-04-03 and 2025-04-04.
- Methods that look at the positions one by one (`simulated`, `scenarios`, `mawja`) have the three best scores. The gap with `filtered` and `extreme` is within luck.

Last months, 8 June to 20 November 2026: 1 day beyond for 1.2 expected on 117 days. Too short to conclude.

### The same method, untouched, on 30 world indices, 67,997 forecasts

| Method | Markets where the count is right | Bunching right | Size right | Beyond the VaR | Chance of another one the day after |
|---|---|---|---|---|---|
| history: 500 days replayed | 12 of 30 | 8 | 11 | 1.47% | 11.1% |
| normal: bell curve, RiskMetrics | 0 of 30 | 23 | 0 | 2.42% | 5.4% |
| garch_t: GARCH, Student tails | 10 of 30 | 29 | 4 | 1.55% | 3.1% |
| filtered: shocks at today's volatility | 26 of 30 | 30 | 26 | 1.28% | 1.2% |
| **mawja: scenarios, Pareto tail** | 27 of 30 | 30 | 27 | 1.21% | 1.0% |
| five_minutes: volatility from five-minute prices | 27 of 30 | 26 | 21 | 1.25% | 2.6% |

The last column is the clearest view of bunching. After a day beyond the VaR, `history` is passed again the next day 11% of the time, the main method 1%,
as on any other day. The count refuses the main method on AEX, BFX, KSE. Portugal is left out of the 31 indices: its file starts too late.

Five-minute prices give a better volatility (section 4), but not a better VaR here: the night is not in them.

### Casablanca

Index (MASI), 5,214 days since 2006:

| Method | Beyond the VaR | Expected | Count, p | Bunching, p | Size, p | Days in red | Score | Capital |
|---|---|---|---|---|---|---|---|---|
| history: 500 days replayed | 71 | 52 | **0.013** | **< 0.001** | **0.002** | 0.8% | -3.673 | 22.3% |
| normal: bell curve, RiskMetrics | 101 | 52 | **< 0.001** | **< 0.001** | **< 0.001** | 2.5% | -3.865 | 17.9% |
| garch_t: GARCH, Student tails | 63 | 52 | 0.143 | 0.231 | 0.202 | 0.6% | -3.952 | 19.2% |
| filtered: shocks at today's volatility | 57 | 52 | 0.505 | 0.160 | 0.282 | 0.0% | -3.969 | 19.0% |
| **mawja: scenarios, Pareto tail** | 57 | 52 | 0.505 | 0.160 | 0.341 | 0.0% | -3.969 | 18.8% |

Eight shares, 3,404 days since March 2013, as the first test found them:

| Method | Beyond the VaR | Expected | Count, p | Bunching, p | Size, p | Days in red | Score | Capital |
|---|---|---|---|---|---|---|---|---|
| history: 500 days replayed | 46 | 34 | 0.051 | **< 0.001** | **0.009** | 0.9% | -3.625 | 23.5% |
| normal: bell curve, RiskMetrics | 60 | 34 | **< 0.001** | 0.405 | **< 0.001** | 2.1% | -3.749 | 19.8% |
| garch_t: GARCH, Student tails | 43 | 34 | 0.138 | 0.121 | 0.491 | 0.9% | -3.808 | 20.9% |
| filtered: shocks at today's volatility | 41 | 34 | 0.245 | 0.521 | 0.101 | 0.9% | -3.825 | 21.3% |
| extreme: the same, Pareto tail | 44 | 34 | 0.101 | 0.133 | 0.189 | 1.0% | -3.826 | 20.8% |
| simulated: 20,000 draws, all positions | 37 | 34 | 0.615 | 0.067 | 0.711 | 0.9% | -3.813 | 21.8% |
| scenarios: past days, all positions | 33 | 34 | 0.857 | 0.330 | 0.912 | 0.0% | -3.614 | 43.1% |
| **mawja: scenarios, Pareto tail** | 35 | 34 | 0.869 | 0.053 | 0.973 | 0.9% | -3.614 | 36.7% |

**The count was right and the forecast was bad.** `mawja` and `scenarios` ask for a VaR of 3.7% and 4.4% on average, the others about 2.2%, and their score is as bad as that of `history`.
Cosumar did not move on two days out of three in 2012 to 2014; the volatility model took still days for calm. After the correction, on the same days, **not blind any more**:

| Method | Beyond the VaR | Expected | Count, p | Bunching, p | Size, p | Days in red | Score | Capital |
|---|---|---|---|---|---|---|---|---|
| history: 500 days replayed | 46 | 34 | 0.051 | **< 0.001** | **0.009** | 0.9% | -3.625 | 23.5% |
| normal: bell curve, RiskMetrics | 60 | 34 | **< 0.001** | 0.405 | **< 0.001** | 2.1% | -3.749 | 19.8% |
| garch_t: GARCH, Student tails | 43 | 34 | 0.138 | 0.121 | 0.491 | 0.9% | -3.808 | 20.9% |
| filtered: shocks at today's volatility | 41 | 34 | 0.245 | 0.521 | 0.101 | 0.9% | -3.825 | 21.3% |
| extreme: the same, Pareto tail | 44 | 34 | 0.101 | 0.133 | 0.189 | 1.0% | -3.826 | 20.8% |
| simulated: 20,000 draws, all positions | 33 | 34 | 0.857 | **0.042** | 0.989 | 0.9% | -3.787 | 22.2% |
| scenarios: past days, all positions | 38 | 34 | 0.503 | 0.074 | 0.307 | 0.0% | -3.801 | 21.8% |
| **mawja: scenarios, Pareto tail** | 39 | 34 | 0.404 | 0.082 | 0.580 | 0.9% | -3.804 | 21.2% |

## 2. Second test, on portfolios never opened

| Expectation | Result | |
|---|---|---|
| Count and size right on the three portfolios | `funds` 34 for 46 (p = 0.07), size p = 0.76; `quiet` 48 for 34 (p = 0.02), size p = 0.20; `many` 7 for 5 (p = 0.35), size p = 0.03 | **no** |
| Score not worse than `filtered` | true on the three; this is the comparison that shows the first defect | yes |
| No bunching on `funds` | p = 0.024: 2 pairs of days | **no** |
| Range of the stress test right 8 times out of 10 | 59 of 64 | yes |

2 expectations of 4 hold. The two corrections do what they should. Two weaknesses remain:

- on shares that rarely trade (`quiet`), the VaR is too low: it is passed on 1.4% of the days instead of 1%. The program now says so when a position often stands still;
- on `many`, 484 days only, the losses beyond the limit are larger than announced.

Ten other funds, 4,568 days since April 2008:

| Method | Beyond the VaR | Expected | Count, p | Bunching, p | Size, p | Days in red | Score | Capital |
|---|---|---|---|---|---|---|---|---|
| history: 500 days replayed | 68 | 46 | **0.002** | **< 0.001** | **0.015** | 9.1% | -3.511 | 25.9% |
| normal: bell curve, RiskMetrics | 92 | 46 | **< 0.001** | **0.047** | **< 0.001** | 5.3% | -3.748 | 20.1% |
| garch_t: GARCH, Student tails | 64 | 46 | **0.010** | **0.013** | **0.002** | 1.3% | -3.822 | 20.9% |
| filtered: shocks at today's volatility | 52 | 46 | 0.358 | 0.139 | 0.393 | 0.0% | -3.844 | 21.1% |
| extreme: the same, Pareto tail | 40 | 46 | 0.388 | **0.048** | 0.675 | 0.0% | -3.846 | 21.9% |
| simulated: 20,000 draws, all positions | 68 | 46 | **0.002** | 0.099 | **0.003** | 2.7% | -3.841 | 20.3% |
| scenarios: past days, all positions | 37 | 46 | 0.182 | **0.035** | 0.705 | 0.0% | -3.856 | 20.8% |
| **mawja: scenarios, Pareto tail** | 34 | 46 | 0.069 | **0.024** | 0.758 | 0.0% | -3.857 | 21.6% |

Four quiet shares of Casablanca:

| Method | Beyond the VaR | Expected | Count, p | Bunching, p | Size, p | Days in red | Score | Capital |
|---|---|---|---|---|---|---|---|---|
| history: 500 days replayed | 50 | 34 | **0.010** | 0.766 | 0.072 | 3.3% | -3.400 | 30.9% |
| normal: bell curve, RiskMetrics | 56 | 34 | **< 0.001** | 0.935 | **0.002** | 0.0% | -3.454 | 27.9% |
| garch_t: GARCH, Student tails | 43 | 34 | 0.138 | 0.294 | 0.234 | 0.0% | -3.481 | 29.5% |
| filtered: shocks at today's volatility | 49 | 34 | **0.016** | 0.231 | 0.114 | 0.0% | -3.472 | 29.4% |
| extreme: the same, Pareto tail | 50 | 34 | **0.010** | 0.222 | 0.093 | 0.0% | -3.470 | 29.1% |
| simulated: 20,000 draws, all positions | 10 | 34 | **< 0.001** | 0.808 | 1.000 | 0.0% | -3.406 | 35.3% |
| scenarios: past days, all positions | 47 | 34 | **0.035** | 0.251 | 0.150 | 0.0% | -3.467 | 29.3% |
| **mawja: scenarios, Pareto tail** | 48 | 34 | **0.023** | 0.241 | 0.199 | 0.0% | -3.467 | 29.3% |

Twenty other shares of Casablanca:

| Method | Beyond the VaR | Expected | Count, p | Bunching, p | Size, p | Days in red | Score | Capital |
|---|---|---|---|---|---|---|---|---|
| history: 500 days replayed | 6 | 5 | 0.609 | 0.056 | **0.008** | 0.0% | -3.180 | 24.5% |
| normal: bell curve, RiskMetrics | 11 | 5 | **0.016** | 0.240 | **0.002** | 0.0% | -3.128 | 26.2% |
| garch_t: GARCH, Student tails | 8 | 5 | 0.187 | 0.604 | **0.009** | 0.0% | -3.304 | 26.7% |
| filtered: shocks at today's volatility | 6 | 5 | 0.609 | 0.698 | **0.029** | 0.0% | -3.327 | 25.7% |
| extreme: the same, Pareto tail | 8 | 5 | 0.187 | 0.604 | **0.043** | 0.0% | -3.346 | 26.1% |
| simulated: 20,000 draws, all positions | 7 | 5 | 0.355 | 0.082 | 0.107 | 0.0% | -3.411 | 26.4% |
| scenarios: past days, all positions | 8 | 5 | 0.187 | 0.113 | **0.017** | 0.0% | -3.317 | 24.3% |
| **mawja: scenarios, Pareto tail** | 7 | 5 | 0.355 | 0.650 | **0.029** | 0.0% | -3.325 | 24.8% |

## 3. Can the judge be trusted?

Invented markets, where the true risk is known (design stage, before the first test).

| Forecast | Refused by the count, 1 year | 13 years | Refused by the size test, 1 year | 13 years |
|---|---|---|---|---|
| Perfect (should be 5%) | 9% | 5% | 7% | 6% |
| 10% too low | 10% | 77% | 28% | 96% |
| 20% too low | 36% | 100% | 72% | 100% |
| 30% too low | 76% | 100% | 96% | 100% |
| Right volatility, bell curve | 11% | 73% | 14% | 54% |

One year of data almost never sees a limit 10% too low. A year in the green proves little.

Average distance to the true VaR of the day: `history` 36%, `normal` 16%, `garch_t` 10%, `filtered` 9%, `mawja` 8%.

## 4. Stress tests, judged like forecasts

28 stretches of 20 days in which American shares lost at least 5%, since 2013. Given only that fall, the loss on the whole portfolio is guessed.

| Way to guess | Average error | Guess too low |
|---|---|---|
| Only the shares move | 1.96% | 22 times |
| Links of the last days | 1.43% | 13 |
| **Links of the bad days** | **1.29%** | 14 |
| All links pushed to one | 2.55% | 10 |

Pushing all links to one is a common recipe: each position moves by the same number of its own volatilities, for or against the shares. It is the worst guess of the four. In February and March 2020, the portfolio lost 18.1%; the best guess said 13.5%, and moving the shares
alone said 7.7%. Even the best way is too low in the largest crisis.

The 90% range held 21 losses of 28 in the first test, 27 after the correction (same events), and 59 of 64 in the second test.

| 20 days | American shares | Portfolio | Shares alone | Last days | Bad days |
|---|---|---|---|---|---|
| 2020-02-21 to 2020-03-20 | -31% | 18.1% | 7.7% | 9.7% | 13.5% |
| 2018-12-03 to 2019-01-03 | -12% | 2.8% | 3.0% | 5.4% | 5.4% |
| 2022-09-12 to 2022-10-10 | -12% | 7.6% | 3.0% | 5.9% | 5.3% |
| 2025-03-07 to 2025-04-04 | -12% | 3.9% | 3.0% | 4.3% | 5.3% |
| 2022-04-20 to 2022-05-18 | -12% | 6.2% | 3.0% | 5.1% | 5.3% |
| 2015-07-28 to 2015-08-25 | -11% | 4.1% | 2.6% | 4.2% | 4.8% |
| 2021-12-29 to 2022-01-27 | -10% | 4.2% | 2.4% | 4.0% | 4.3% |
| 2018-10-01 to 2018-10-29 | -10% | 4.5% | 2.4% | 4.1% | 4.3% |

## 5. Volatility, and whether the news help

On 30 indices, 2013 to February 2022, tomorrow's variance is announced and compared with the one measured every five minutes (loss of Patton, lower is better):
RiskMetrics 0.272, GARCH 0.239, five-minute variances 0.198. Five-minute prices win on 27 of 30 markets, clearly on 22.

For the S&P 500, 2,290 days:

| Signal added | To what | Change of the loss | p |
|---|---|---|---|
| Tone of the news | prices | +0.7% | 0.060 |
| VIX | prices | -8.7% | **< 0.001** |
| Tone of the news | prices and VIX | -0.1% | 0.861 |

The tone of the newspapers adds nothing. Here it is known one day later, which is generous: the index is published once a week. With seven days, the result is the same (p = 0.84).
This last figure was computed again: a mistake in the first run had made it eight days, found when the whole study was run a second time. The conclusion did not move.

## 6. Calm and rough states

A hidden Markov model with three states. Rule: stay out when tomorrow is probably rough.

| | Gain per year | Volatility | Gain for the risk | Deepest fall |
|---|---|---|---|---|
| Do nothing | 7.0% | 8.7% | 0.82 | 20% |
| Rule, with what was known | 6.9% | 7.7% | 0.90 | 19% |
| Rule, with hindsight (impossible) | 7.9% | 7.3% | 1.08 | 13% |

Hindsight more than triples the advantage of the rule. With what was known, the advantage cannot be told apart from luck: interval of the difference -0.09 to +0.25.
In 2020, the rough state began on 2020-02-27 and was recognised 8 sessions later, after a loss of 3.9%.

## 7. Watching the worst days when choosing the mix

Monthly, 0.05% paid on what is bought or sold.

| | Gain per year | Volatility | Gain for the risk | ES 97.5% that came | Deepest fall | Traded per year | Beyond its own VaR |
|---|---|---|---|---|---|---|---|
| The chosen mix | 6.9% | 8.6% | 0.82 | 1.62% | 20% | 13% | 33 for 34 |
| One ninth each | 5.5% | 8.4% | 0.68 | 1.55% | 19% | 14% | 37 for 34 |
| Least ES | 2.4% | 5.8% | 0.43 | 1.11% | 20% | 132% | 56 for 34 |
| Chosen mix, ES under 1.5% | 5.7% | 7.7% | 0.75 | 1.45% | 20% | 66% | 37 for 34 |

- The mix with the least ES keeps its promise on ordinary bad days, and still falls 20% at the deepest, as much as the chosen mix: it was full of bonds in 2022.
- Its gain for the risk is worse than that of the chosen mix, and this is not luck.
- **It passes its own VaR 56 times for 34 expected.** A mix chosen on the scenarios that measure it always looks safer than it is.
- Keeping the chosen mix and moving only when the ES passes a ceiling changes little.

## 8. Checks on the data

- The two copies of the fund prices agree on 1,867 days, the largest difference being 0.1 hundredths of a percent. Both come from Yahoo Finance: this checks the copies, not Yahoo.
- The Casablanca index of the exchange and the long file differ on 3 days of 560. The largest gap is on 2025-12-26: 2.6%. The exchange was right, the next opening shows it.
- Casablanca prices are corrected for splits, not for dividends. The day a dividend is paid looks like a small loss.
