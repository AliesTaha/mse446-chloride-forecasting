# Retrospective selection using only earlier years

Protocol recorded after inspection of the original test results and earlier-year fixed-setting backtests, but before running this extension. This is exploratory. It cannot restore an untouched test set or replace the original proposal hypothesis.

## Question

Does the earlier-year comparison change when each outer forecast year uses hyperparameters selected strictly before that year, instead of the settings originally selected on 2021–2022?

This addresses the selection-timing limitation of the earlier descriptive backtests. It is a nested chronological holdout design: one inner validation year within each outer fitting window, not a claim of a completely independent nested cross-validation study.

## Fixed design

For outer forecast years 2016, 2017, 2018, 2019 and 2020:

1. Fit candidate models on 2010 through two years before the forecast year. For example, the 2016 forecast uses inner fitting through 2014.
2. Determine inner station eligibility using at least 24 valid visits during that inner fitting period. Build examples using three strictly prior valid readings. Validate on the immediately following year, e.g. 2015 for the 2016 forecast. Do not use outer-year targets or coverage to select settings.
3. Select each model's parameters by inner validation MAE with nonnegative prediction clipping. Use the original small grids: Ridge alpha in [0.1, 1, 10, 100, 1000]; histogram boosting max_leaf_nodes in [7, 15, 31], l2_regularization in [0, 10, 100], and min_samples_leaf=30. Preserve grid order as the deterministic tie-break. Keep 200 iterations, learning rate .08, squared-error loss, seed 446 and no random internal early stopping.
4. Independently derive outer station eligibility using all fitting-period visits through the year before forecasting. Refit the selected configuration on those feature-eligible rows. Forecast the next year using the same historical availability assumptions and ten features as the original study.
5. Compare persistence, the feature-eligible station-season median, Ridge and boosting on identical outer test visits. The baseline definition remains unchanged. No classifier, threshold optimization, absolute-error model, feature search or physical covariates are added in this extension.

The outer cohorts should exactly match the corresponding original earlier-year backtests. Assert station/date/target identity; do not silently score a different subset. Record all inner trial results, inner cohort counts, selected settings, outer fitting counts and outer predictions.

## Evaluation and interpretation

Report per-year and pooled descriptive MAE/RMSE for all four methods, and differences from the fixed-setting backtest on identical visits. The primary question is whether the earlier baseline advantage remains when selection is restricted chronologically. Report whichever result occurs.

The data, features, preprocessing and candidate grid were designed with later knowledge, and all years have already been inspected. Earlier-only parameter selection fixes a concrete timing issue; it does not make the entire research process prospectively independent. Do not claim confirmatory significance or tune the design further based on favorable outer-year results. Keep the original 2023–2025 result and its failed improvement hypothesis unchanged.
