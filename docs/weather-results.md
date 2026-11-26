# Exploratory weather pilot: results

This is a retrospective extension under the committed weather protocol, not a replacement for the primary study. Fixed structural settings selected on later validation years were reused. The result does not establish historical model-selection performance or real-time weather availability.

The fixed training-coverage ranking selected 20 PWQMN stations. Sixteen had a qualifying climate station within 25 km; their seven distinct weather series were acquired and pinned. Complete seven-day precipitation and temperature windows existed for only **359 of 1,846** available primary rows (19.4%). Only four PWQMN stations supplied sufficient complete fitting history. No excluded site was replaced and no missing daily value was converted to zero.

All five annual folds met the fixed minimum-data gates. They yielded **179 forecast visits at four stations**. Each model used identical fitting and forecast rows; the weather model added only the two prespecified summaries to the original ten predictors.

| Forecast year | Visits | Seasonal median MAE | History-only boosting MAE | Weather boosting MAE | Weather minus history MAE |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2016 | 40 | 110.22 | 139.05 | 135.63 | -3.42 |
| 2017 | 38 | 140.50 | 240.05 | 232.80 | -7.25 |
| 2018 | 48 | 180.21 | 227.51 | 240.11 | +12.60 |
| 2019 | 43 | 118.40 | 143.79 | 130.64 | -13.15 |
| 2020 | 10 | 100.60 | 366.86 | 407.10 | +40.24 |
| Pooled | 179 | 136.85 | 198.08 | 198.24 | +0.17 |

All errors are in mg/L. Negative paired MAE differences favor adding weather. Weather helped in three years and hurt in two; pooled MAE was slightly higher with weather, and pooled RMSE was 440.79 versus 434.08 mg/L. The seasonal median had lower MAE than both boosting versions in every fold. The 2020 result contains only ten visits and should not be treated as a stable annual estimate.

This pilot supplies no consistent advantage for these two weather proxies under these settings. It does not show that precipitation, temperature or hydrology are unimportant. Severe complete-case selection, only four represented sites, geographic proxy error, conservative flag exclusions, a fixed short history window and limited training rows constrain interpretation. These scores cannot be compared with full-cohort scores to attribute a difference to weather alone. No new significance test or operational readiness claim is made.

The source snapshots contain revised historical archive values, not historical publication timestamps. The seven dates d-8 through d-2 are an explicit availability assumption. Total precipitation includes snowfall water equivalent; it is not a direct road-salt or streamflow measurement. No river-connectivity join or streamflow feature was fitted.

## Reproduce and inspect

After primary feature preparation, run `uv run python -m chloride.weather_experiment`. It reconstructs the fixed station selection and daily windows from pinned responses, saves every matched row and a station/year/season coverage ledger, then refits all five comparisons. Outputs are under `results/weather/`; the clean-run aggregate reference is `docs/receipts/weather-summary.json`.

At this checkpoint the local run completed at f8fc9d1 with 106 tests passing. The saved-output verifier now passes: it regenerates the station/window cohort, checks coverage and exact forecast identities, recomputes baseline and model metrics and compares the frozen scientific reference. Fresh Linux run 45890333569 passed the complete replay, and its scientific weather summary matches the local reference at unchanged tolerances; see `docs/receipts/weather-linux-reproduction.json`. The earlier verified handoff ZIP does not include this extension. Report Appendix E presents this result. The presentation's physical-source appendix now points to the separate weather pilot and no longer says that no weather features were fitted. The pilot is supplementary to the timed main presentation.
