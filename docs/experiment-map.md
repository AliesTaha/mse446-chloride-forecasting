# Which experiment answers which question?

Use this map when rehearsing or reading the report. The primary claim belongs to the original 2023–2025 comparison. Later extensions answer narrower questions and do not replace that result. Every row below names its own comparison population; errors from different rows are not a model leaderboard.

| Analysis | Question and comparison | Forecast population | Where to inspect |
| --- | --- | --- | --- |
| Original primary study | Does the specified boosting model improve MAE by at least 5% over the strongest comparator, with the paired interval excluding zero? | 10,630 visits in 2023–2025; 416 established stations | Main slides 1–8; `results/evaluation.json` → `primary`; `experiment.py` |
| Thirty-day availability | What changes if history and refit labels become available 30 days after collection? Same original settings, refitted with the delayed inputs/labels. | 10,630 visits; the explicit common-cohort comparison checks row alignment | Main slide 11; `evaluation.json` → `lag30_common`; `data.py` and `experiment.py` |
| Half-limit substitution | How sensitive are the results to replacing censored/trace readings by half their stated bound? | 10,714 substituted-label visits; separately compare 10,630 shared uncensored visits | Main slide 11; `evaluation.json` → `censor_half` and `censor_half_common` |
| Fixed-setting earlier years | Do the rankings persist, and do loss, input groups or a direct classifier alter performance? | 13,814 visits across 2016–2020 | Main slides 9–10; report Appendices A–B; `backtest.py` |
| Earlier-only parameter selection | Does choosing settings from the immediately preceding year change the earlier-year comparison? | The same 13,814 outer forecast visits | Report Appendix D; `historical_selection.py` |
| Pooled versus local Ridge | How do pooled and station-specific pipelines compare with the same eight inputs and fixed alpha? | 13,658 earlier-year visits; stricter fitting-history gate | Report Appendix F; `station_models.py` |
| Weather pilot | Do two prior-weather summaries help on the identical complete-case cohort? | 179 earlier-year visits at four sites | Report Appendix E and optional slide 18; `weather_experiment.py` |
| Spatial uncertainty | Does changing the resampling unit affect the uncertainty interval? No model is refitted. | The original 10,630 visits retained in all eight partitions | `experiment-plan.md`; `scripts/audit_spatial_uncertainty.py` |

Paths ending in `.py` without a directory refer to `src/chloride/`. Generated JSON files are under `results/`; committed reference summaries are under `docs/receipts/`.

## Comparisons that are defensible

- Compare the four primary methods within `evaluation.json` → `primary`: their station/date/target rows are identical.
- Compare the delay or censoring scenario with the primary model using its named common-cohort section. Report the full substituted-label cohort separately.
- Compare the earlier-only selection with fixed-setting forecasts on the verified identical outer rows. This evaluates a selection procedure; it does not create a new untouched study.
- Compare pooled and local Ridge within the station-model experiment. Both omit coordinates and satisfy the same extra fitting-row gate.
- Compare weather and history-only boosting within the weather pilot. Their fitting and forecast rows match; the added weather features are the intended difference.

## Comparisons that need qualification

Do not subtract the weather pilot's error from the primary model's error and call it the effect of weather: years, stations, coverage and fitting cohorts differ. Likewise, local Ridge's error in Appendix F cannot be compared directly with primary Ridge to isolate station-specific modeling. Compare it with the pooled Ridge refitted in Appendix F.

The fixed-setting earlier-year models use settings selected on later validation years. The selection extension instead uses earlier observations for each selection step, but its design was proposed after results were inspected. Both are explicitly exploratory. A chronological split alone cannot undo later knowledge used to choose the analysis.

## What the audits add

Source reconstruction checks the transformation from CSV records to visits and features. Saved-estimator replay checks serialization and prediction consistency. The large-error diagnostic explains three selected local-Ridge calculations without deleting them. These are evidence about computation and selected failures; none is a new forecast comparison, a certificate of laboratory accuracy or proof of ecological causation.

For the ten-minute recording, use the main slide sequence and the planned script. Keep supplementary experiments available for questions; adding every appendix would crowd out the required code explanation and the group's disclosure. If the group elects to present an extension, allocate time to its purpose, corresponding code, illustration and supported insight, then rehearse the complete revised recording.
