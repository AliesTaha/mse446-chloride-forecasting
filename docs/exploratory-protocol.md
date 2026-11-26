# Exploratory extension protocol

Status: specified before running the extension, but after inspecting the original 2023–2025 test outcomes. These analyses are exploratory. They must never be described as confirmation on an untouched test set, and they must not replace the original frozen comparison or its negative result.

## Questions

1. Is the historical median advantage stable across earlier years or concentrated in the 2023–2025 period?
2. Does absolute-error training change the error tradeoff compared with squared-error boosting?
3. How much do location, cyclic month, and recent history contribute under temporal evaluation?
4. Does a dedicated high-concentration classifier provide a different precision/recall tradeoff from thresholded regression?
5. Are errors dominated by a few stations, extreme observations, seasons, or long forecast gaps?
6. Does allowing the historical baseline every valid fitting-period visit (including early visits without three lags) materially change its score?

## Earlier-year temporal evaluation

Use expanding fitting windows ending 2015, 2016, 2017, 2018, and 2019; forecast the following calendar year. Derive station eligibility independently within each fold, using at least 24 valid readings available by that fitting cutoff. Do not reuse the 2020-selected station cohort for earlier folds. Build strictly historical features and use the same evaluation visits for all compared methods within each fold.

Use a small, explicit fixed configuration rather than a wide search. Original parameters were selected in 2021–2022, so using those parameters on earlier folds is descriptive stability analysis rather than an independent historical model-selection simulation. Any fully nested temporal selection must be implemented and labeled separately. Report fold-specific counts, station counts, MAE/RMSE, and pooled out-of-fold descriptive values; do not pretend folds with overlapping stations are independent replicates.

## Fixed exploratory models

- Original last-value and seasonal-median baselines, Ridge, and squared-error boosting.
- Absolute-error boosting with the original structural settings, to isolate the training-loss choice.
- A dedicated histogram gradient boosting classifier for target >120 mg/L, with a fixed 0.5 threshold plus a precision/recall curve. Do not select a favorable threshold on the 2023–2025 outcomes. Any selected operational threshold requires an explicit validation-only cost rule.
- Feature ablations for squared-error boosting: history only; history plus month; history plus coordinates; complete original feature set. Keep structural settings fixed.

## Diagnostics

Generate station-level paired error differences, sample-count distributions, concentration/error quantiles, calendar-year results, error versus time since prior visit, and a small deterministic set of station traces. Select trace stations by training-period coverage or a declared sampling rule, not by attractive test performance. Distinguish winter sampling sparsity from concentration patterns.

Compare the original median's eligible fitting rows with all valid fitting-period visits as a separate baseline-definition sensitivity. This does not retrospectively redefine the original baseline.

## Reporting and limitations

Every extension table must identify its data period, selection status, model configuration, cohort rule, and whether labels were previously inspected. Avoid significance claims across a large collection of exploratory comparisons. Keep the original primary result, its confidence interval, and its conclusions visible. Explanations must address station heterogeneity, correlated predictors, observation scheduling, unknown release times, omitted physical drivers, and the distinction between concentration prediction and ecological exposure.

## Physical drivers

First assess official rainfall/streamflow source availability, station matching, historical coverage, measurement timing, and feasible aggregation. Do not fabricate spatial joins or assume a weather station represents a catchment. A documented infeasibility finding is preferable to a poorly justified covariate. Any addition must be labeled exploratory, with provenance and leakage checks.
