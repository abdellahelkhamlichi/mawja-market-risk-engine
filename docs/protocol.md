# Protocol

Written and committed before any method was run on a day after 31 December 2012, or on the Casablanca market. The Git history shows the order (commit `7c93b61`).

## Question

Each evening, a program says how much a portfolio can lose tomorrow. Two numbers:

- **VaR 99%**: the loss that should be passed one day in a hundred;
- **ES 97.5%**: the average loss of the worst days, two and a half in a hundred. It is the measure used by the Basel committee since its 2016 reform.

Is the program right? Which method should a risk department trust, and what does a wrong one cost?

## Data

| Set | What | Days | Source |
|---|---|---|---|
| World mix | nine funds listed in New York: shares, bonds, gold, raw materials | April 2007 to November 2026 | Yahoo Finance prices kept in two public repositories |
| World indices | 31 share indices, with the variance measured every five minutes | 2000 to February 2022 | Oxford-Man Institute library |
| Casablanca, index | MASI | 2005 to December 2026 | three public files, the last one from the exchange |
| Casablanca, shares | eight shares, equal weights | March 2012 to December 2026 | two public files |
| News | daily tone of 24 American newspapers | 1980 to February 2022 | Federal Reserve Bank of San Francisco |

Every file is pinned by commit and SHA-256 in `configs/sources.yaml`.

**Design years**: until 31 December 2012, on the world mix and on the world indices. Methods were compared and the main one was chosen there.
**Test years**: from 2 January 2013. **Casablanca is a test for all its years**, because no method was tried on it.

What was seen before the freeze, outside the design years:

- the checks between copies of the same prices, the share of days without a move, and the first and last days of each file;
- for Casablanca, the volatility and the worst day of each year, and the largest moves of the shares, while checking the files;
- what everybody knows: markets were rough in 2020, 2022 and 2025.

No forecast, no count of days beyond a VaR, and no result of a strategy was computed on these years.

## What is frozen

The eight methods of `src/mawja/models`, the tests of `src/mawja/backtest`, the stress tests, regimes, allocation and volatility models, and the settings in
`configs/mawja.yaml`. The main method is **`mawja`**: the shocks of the last 1,000 days, freed from the volatility and the correlations of their day, given those of today,
then a Pareto law for the worst tenth. On one index, the correlations disappear and the rest stays.

It was chosen on the design years because it had the best score there and the right number of days beyond. The difference with its neighbours was small:
`simulated`, `scenarios` and `extreme` could not be told apart from it.

Every forecast for a day uses the days before it only. Parameters are estimated again every five days, on at most 1,000 days.

## The judge was tried first

On simulated markets, where the true risk of each day is known (`artifacts/evidence/design/known_law.json`), the tests refuse a perfect forecast about as often as they
should, and one year of data is not enough to see a wall 10% too low. That is why the test lasts thirteen years.

## Expectations, written now

World mix, 2 January 2013 to 5 June 2026:

1. The main method passes the three tests at the 5% level: number of days beyond the VaR (Kupiec), no bunching (Christoffersen), size of the losses beyond (Acerbi and
   Szekely).
2. It spends no day in the red zone of the Basel committee.
3. Its score (Fissler and Ziegel) is better than that of `history`, with p below 5%, and it stays in the set of the best methods (Hansen, 10%).
4. `history` and `normal` each fail at least one of the three tests.

Other markets, nothing being changed:

5. On the world indices since 2013, the main method passes the count test in at least 85% of the markets, and `normal` in less than half.
6. On the Casablanca index, 2006 to 2026, and on the eight shares, 2013 to 2026, it passes the count test.

Decisions:

7. Stress tests: when American shares lose at least 5% in 20 days, the loss on the whole portfolio guessed from the links of the bad days is at least 15% closer to the
   truth than if only the shares moved, and falls in its 90% range at least 8 times out of 10.
8. Minimising the ES lowers the ES that comes by at least 20%. It does **not** prove a better gain for the same risk: the interval of the difference contains zero.
9. The tone of the news adds nothing to prices and the VIX for tomorrow's variance (difference not significant).
10. A model of calm and rough states looks much better with hindsight than with what was known.

The last months, 8 June to 20 November 2026, are given apart: 117 days are too few to conclude.

If an expectation fails, the results say so. If the program is corrected afterwards, the corrected results are given next to the first ones and are not called blind.

---

# Second test

Written after the first one, and committed with the corrected program before any forecast was made on the new portfolios.

## Why

The first test (`artifacts/evidence/test`, commit `7c93b61`) found two defects.

1. **Casablanca, eight shares.** The number of days beyond the VaR was right, 35 for 34 expected, and the forecast was bad all the same: on average a VaR of 3.7% where one
   method after another says 2.1%, and a much worse score. Cosumar did not move on two days out of three in 2012 to 2014. The volatility model took these still days for
   calm, and every small move after them for a storm. Now a position that often stands still brings no news on the days it does not move.
   The count test alone would have let this through.
2. **Range around a stress test.** 21 losses out of 28 fell in the 90% range. The guess used the links of the bad days, the doubt around it those of the last days,
   which are calmer. Both now come from the bad days.

The bunching test also refused the main method on the world mix (p = 0.040, limit 0.05). Two pairs of days in thirteen years make the difference: June 2013 and April 2025.
Nothing was changed for this.

## Portfolios

| Name | What | Days of forecast |
|---|---|---|
| `funds` | ten other funds listed in New York, equal weights, among them energy, banks, silver and oil | April 2008 to June 2026 |
| `quiet` | four shares of Casablanca that stand still on 29% to 48% of the days | March 2013 to December 2026 |
| `many` | the twenty most traded other shares of Casablanca, chosen on the money traded in the first 250 days of the file | December 2024 to December 2026 |

The crises are the same as in the first test, so this is not a new history. The positions are new. Before the freeze, the files were checked for holes, days without a
move, and moves larger than the exchange allows; one was found (CMT, 16 September 2026, halved), and such moves now count as operations on the share, not as losses.

## Expectations

1. On each portfolio, the main method passes the count test and the size test at 5%.
2. On each portfolio, its score is not significantly worse than that of `filtered`, a method that never looks at the positions one by one. This is the comparison that
   shows the first defect.
3. On `funds`, it passes the bunching test.
4. With small American shares (IWM) as the driver, at least 80% of the losses fall in the 90% range.
