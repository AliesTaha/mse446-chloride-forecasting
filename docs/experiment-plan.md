# Experiment plan (before test evaluation)

Target: chloride mg/L at the next observed visit, conditional on its date, at previously monitored stations. This is a pooled model, not a separate model per station and not forecasting unseen stations.

Eligibility: at least 24 valid observations in 2010–2020; at least three strictly earlier station visits per forecast. Eligibility never depends on test outcomes.

Features: previous three valid measurements, mean and sample standard deviation (ddof=1), days since last available measurement, latitude, longitude, month/season encoded cyclically. No current-visit chemistry, future data, or target-derived station selection.

Methods: persistence; training-only station-season median with station median fallback; training-only imputation/scaling with Ridge; histogram gradient boosting. Small fixed validation grid; no test tuning. Compare MAE on identical eligible rows. Disable random internal early-stopping split for boosting.

Refit selected models and median baseline through 2022; evaluate 2023–2025. Prior test measurements may supply subsequent features, but models are not retrained. Clip negative predictions to zero uniformly.

Primary hypothesis: boosting improves test MAE at least 5% over the strongest comparator, with a paired station-cluster bootstrap 95% interval for comparator MAE minus boosting MAE excluding zero. Report all pairwise intervals and the strongest test comparator transparently; model selection uses validation only.

Secondary: RMSE, equal-station macro MAE, seasonal error, precision/recall and counts for values strictly above 120 mg/L. This threshold does not establish chronic ecological harm. Permutation importance uses validation only.

Sensitivity: assume results available before later visits in primary analysis; repeat with a conservative 30-day measurement availability lag. Report primary and lagged analysis on their common test rows too. Censoring rule and duplicate handling will be frozen after reading official codes, before model fitting. Test labels are not used to choose these rules.

Limitations: retrospective scheduling; unknown lab release times; irregular sampling; no rainfall, streamflow, upstream connectivity, or transport physics. Address TA feedback by stating these limitations rather than presenting omitted covariates as modeled. Optional classifier is outside the original scope; thresholded regression is the proposed secondary analysis.

## Data rules frozen after schema/code audit, before model fitting

The source changes schema in March 2021. Normalize station IDs as 11-digit strings and dates as calendar dates. Chloride is CLIDUR in legacy files and Chloride in modern files; both use mg/L. Preserve file, method, qualifiers, and censor flags in the audit.

Primary analysis excludes below-limit/trace observations and approximate or unreliable remarks; it does not substitute zero for an unobserved concentration. Permit blank remarks and RRV (repeat-verified) only. Exclude unknown remarks conservatively (including legacy UAL, absent from current dictionary). Keep complete-case measured chloride targets only. Censoring sensitivity adds below-limit/trace observations at one half their stated detection limit, or half the reported legacy bound when no explicit limit is available. This is a substitution scenario, not recovered ground truth. Its training-only station eligibility is frozen to the primary cohort.

Duplicates: after removing invalid/qualified records, prefer uncensored over censored records, then verified repeats over unmarked records; take median of equal-priority same-station same-date values. Treat a day as one visit so same-day measurements cannot leak into predictors. Report affected records. Coordinates must be unique per station; conflicting catalogue pairs are conservatively left missing, and ML preprocessing fits median imputation on fitting data. The geographic-block sensitivity separately requires finite, unique coordinates for every evaluated station and fails rather than dropping stations. Coordinate metadata represents the current catalogue, so historical relocation cannot be excluded.

For the censoring sensitivity, assess performance both on its own substituted-label cohort and on shared uncensored primary test visits. The primary hypothesis applies only to the complete-case primary analysis. Thirty-day lag sensitivity uses the same hyperparameters selected for the primary analysis, refitted on lagged training features; no sensitivity-driven retuning.

Coordinate audit amendment (before fitting): station 04001311502 appears with two different river names, one with no coordinates. All ambiguous coordinate IDs are left missing rather than arbitrarily choosing a location. Training-only median imputation handles missing coordinates if such stations meet eligibility.

Post-evaluation correctness correction: review found that the 30-day sensitivity initially delayed feature availability but did not delay the final training-label cutoff. Corrected the lag30 refit to use labels collected no later than 2022-12-02 (30 days before 2023-01-01). Replayed evaluation with identical frozen hyperparameters. This correction does not affect the primary analysis or change its hypothesis; no model tuning followed test inspection.

## Exploratory spatial uncertainty sensitivity

The protocol was committed before this extension ran, after the original test outcomes had already been inspected. All eight geographic partitions retain all 10,630 visits and 416 stations. The point difference remains -2.075 mg/L (seasonal-median MAE minus boosting MAE).

| Cell width (degrees) | Latitude, longitude origin | Occupied cells | 95% percentile interval (mg/L) |
| --- | --- | ---: | --- |
| 1 | 0, 0 | 27 | [-4.011, -0.356] |
| 1 | 0, 0.5 | 28 | [-4.478, -0.128] |
| 1 | 0.5, 0 | 33 | [-4.017, -0.692] |
| 1 | 0.5, 0.5 | 31 | [-3.759, -0.170] |
| 2 | 0, 0 | 13 | [-4.114, -0.226] |
| 2 | 0, 1 | 15 | [-3.987, 0.041] |
| 2 | 1, 0 | 14 | [-2.823, -0.904] |
| 2 | 1, 1 | 15 | [-3.028, -0.728] |

One partition includes zero. The original station interval remains the primary result; these findings qualify how strongly its exclusion of zero generalizes to larger dependence units. The failed boosting-improvement hypothesis is not converted into support. Angular cells are neither equal-area nor hydrological regions, and this does not demonstrate independence between cells. The grouping choices are sensitivity assumptions, not estimated correlation lengths.

Run `uv run python scripts/audit_spatial_uncertainty.py` after primary reproduction, or use the full reproduction command. The code verifies original artifact hashes, requires exact test-feature/prediction joins and a complete, consistent coordinate pair for every station, then reports every partition against the committed reference. No stations are dropped and no models are refitted by this analysis.
