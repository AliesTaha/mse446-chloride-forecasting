# Descriptive sampling-gap coverage diagnostic

This diagnostic is specified after inspecting the station-model results and three extreme 2020 errors. It is exploratory, not a new hypothesis test. It preserves all saved predictions and settings.

For every station-model forecast in 2016–2020, reconstruct that fold's eligible fitting cohort. Compute the minimum and maximum `days_since` among fitting feature rows for the same station. Classify the forecast gap as below the minimum, within the inclusive range, or above the maximum. Use no forecast targets to define these ranges. Retain every one of the 13,658 forecasts, with a one-to-one station/date join. Do not add a margin, choose an outcome-driven gap threshold, or collapse empty groups into zero errors.

For each year and for all years pooled, report all three groups: visits, distinct stations, each existing method's MAE/RMSE, and each group's share of that method's total absolute and squared error in the corresponding year or pooled cohort. Empty groups have null MAE/RMSE. If the total error denominator is zero, its share is null. Check that group counts and error sums reconcile with the unpartitioned cohort.

Write row-level range bounds, membership, keys, targets and original predictions to a CSV, plus a summary and provenance. Verify the original source snapshot and prediction checksum and reconstruct the existing station-model results before computing the diagnostic. No estimators are fitted, no rows are removed, and no model or threshold is selected.

The ranges describe one predictor, not joint distribution shift. Stations and years differ across groups; group error differences do not isolate a causal effect of the sampling gap. An observed long gap does not establish why sampling was interrupted. This is supplementary explanation, not an added timed presentation segment.
