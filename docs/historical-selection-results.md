# Historical selection audit

Selecting boosting settings from earlier data improves its descriptive 2016–2020 pooled MAE from 29.92 to 28.30 mg/L. The station-season median remains better at 23.40 mg/L and has lower MAE in each of the five forecast years. The original 2023–2025 result is unchanged.

## What changed

The earlier fixed-setting backtest reused settings selected on 2021–2022. This extension fits each candidate through forecast year minus two, validates in the immediately preceding year, then refits the selected candidate through that year. For 2016, those boundaries are 2014, 2015 and 2015. Eligibility is derived separately from each fitting window; preprocessing is fitted only on its fitting data. The original ordered grid supplies 14 candidates per fold, or 70 fits.

| Forecast year | Visits | Median MAE | Earlier-selected boosting MAE |
| --- | ---: | ---: | ---: |
| 2016 | 2,854 | 24.96 | 29.28 |
| 2017 | 3,123 | 18.80 | 27.78 |
| 2018 | 3,352 | 22.78 | 28.05 |
| 2019 | 3,356 | 22.32 | 22.66 |
| 2020 | 1,129 | 37.27 | 44.74 |
| Pooled | 13,814 | 23.40 | 28.30 |

MAE is measured in mg/L. Pooled values weight visits, not years equally. All outer station/date/target combinations must match the fixed-setting backtest. The 2019 difference is small; five descriptive wins are not an independent significance test.

## Evidence and limits

The protocol was committed before this extension ran. However, the dataset, features, grid and outcomes were already inspected. Chronological selection fixes the within-fold parameter timing; it does not create untouched confirmation. No primary model or hypothesis was replaced.

Run the primary and exploratory reproduction commands, then `bash scripts/reproduce_historical_selection.sh`. The saved verifier checks chronology, complete candidate grids, recorded MAE winners, prediction hashes, identical cohorts, all outer metrics and the frozen reference. A fresh Linux run executed all fits and passed; its downloaded predictions passed an additional local verification with the original tolerances. See `receipts/historical-selection-reproduction.json` for the exact revision and workflow.

The nine-page report includes this comparison in Appendix D. The ten-minute presentation retains its existing fixed-setting comparison, accurately labeled as such; this additional audit is supplementary evidence.
