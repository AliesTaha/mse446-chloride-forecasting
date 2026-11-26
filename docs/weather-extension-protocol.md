# Exploratory weather-feature comparison protocol

Status: specified after primary and earlier-year results were inspected, before acquiring the additional daily weather series or fitting this extension. This does not replace the frozen primary experiment. The question is whether two nearby weather summaries improve the same fixed boosting model on a clearly defined weather-complete subset.

## Sources and timing

Use ECCC's official `climate-daily` collection, the already pinned Ontario climate station inventory, and the original checksum-verified PWQMN primary features. The official [data description](https://eccc-msc.github.io/open-data/msc-data/climate_obs/readme_climateobs_en/) explains that this service contains a selected subset of climate stations and daily observations from daily and hourly observing systems. The [collection schema](https://api.weather.gc.ca/collections/climate-daily/schema?f=html) identifies `LOCAL_DATE`, `TOTAL_PRECIPITATION`, `MEAN_TEMPERATURE` and their flags. The [ECCC glossary](https://climate.weather.gc.ca/glossary_e.html) defines total precipitation in millimetres, including the water equivalent of snow, and mean temperature in degrees Celsius. Its climatological-day definition can include observations from the following morning; this supports leaving a full intervening date unused, without establishing publication timing. Sources inspected November 26, 2026.

Record exact queries, response hashes, retrieval times, pagination and station/date checks. Pin acquired responses for offline replay. Missing records are not zero precipitation. Accept only finite values with blank/null flags; precipitation must be nonnegative. This conservative rule does not reinterpret trace or accumulated amounts as exact daily measurements. Fail on duplicate station/date records rather than silently choosing one.

Daily archives can be revised and do not supply historical publication timestamps. Treat dates as local observation dates. For a chloride visit on day d, use the seven dates d-8 through d-2 inclusive, leaving the previous day and visit day unused. This is an explicit availability assumption, not proof that each value was published by prediction time. No same-day weather or future forecast outcomes enter a predictor.

## Fixed pilot selection

Rank PWQMN stations by number of original primary feature rows in 2010-2015, descending, with station ID ascending for ties. Select the first 20 with at least 24 such rows and finite unique coordinates. This uses training coverage, not chloride magnitude or test performance. Do not replace a selected station if weather is sparse.

For each, choose the nearest climate station from the pinned inventory whose daily date span covers January 1, 2010 through December 31, 2015. Break exact distance ties by climate ID. Retain only matches within 25 km; report exclusions and all distances. Do not choose a different station based on later weather coverage or forecasting results. A nearby weather station is an atmospheric proxy, not a validated catchment measurement. The current catalogue does not prove historical locations or historical availability of its metadata.

Fetch daily data from December 24, 2009 through December 31, 2020 for the distinct selected climate IDs. Date-span metadata is a candidate filter, not evidence that every daily value exists. Keep an explicit acquisition and missingness ledger.

## Two additional predictors

- Sum of total precipitation over the seven specified dates, in millimetres.
- Mean of daily mean temperature over those dates, in degrees Celsius.

A visit is weather-complete only when every one of the seven dates has both accepted values. Do not replace missing weather with zero, interpolate, shorten a window or choose a different nearby station. Report the eligible and complete counts by station, year and season so selection effects remain visible.

## Comparison and guardrails

Forecast 2016, 2017, 2018, 2019 and 2020 separately, fitting on all earlier weather-complete primary rows from 2010 onward. Within each fold, retain only pilot stations with at least 24 weather-complete fitting rows. Require at least two fitting stations, 100 fitting rows and at least two forecast stations; otherwise report the fold as insufficient rather than relaxing the thresholds.

Fit three methods on identical fitting rows and evaluate identical forecast rows:

1. Station-season median, with station median fallback.
2. Histogram boosting using the original ten predictors.
3. The same histogram boosting settings using those ten predictors plus the two weather summaries.

Use the original frozen boosting structural settings, seed, number of iterations, loss and clipping. Each fitted pipeline learns any preprocessing only from its fitting rows. These settings were selected on later 2021-2022 validation data, so the extension is a retrospective exploratory comparison, not an earlier-only model-selection simulation. No weather-driven hyperparameter search or result-based changes to feature windows, cohort or station selection are permitted under this protocol. Any later change requires a separately disclosed amendment.

Report each fold's visits/stations and MAE/RMSE for all methods, pooled visit-weighted MAE/RMSE, and paired absolute-error differences for weather versus history-only boosting on the identical forecast visits. Also report completeness and selection losses. Do not compare these subset scores with the original full-cohort scores as if only the feature set changed. No causal interpretation, operational availability claim, universal advantage or new confirmatory hypothesis test is supported.

## Deliverable scope

If feasible, save reproducible acquisition, feature generation, fitting, prediction and verification code, tests with hand-calculable windows and leakage/missingness cases, pinned receipts and a concise results note. A failed coverage gate is a reportable feasibility result. Keep the primary results and existing ten-minute presentation intact until evidence warrants a clearly labeled supplementary revision. Streamflow remains outside this experiment because nearest-gauge distance does not establish river connectivity.

Implementation clarification before fitting: the two-station minimum applies to both fitting and forecast cohorts; folds with fewer forecast stations are reported as insufficient. This makes the original station-count gate explicit without selecting from model results.
