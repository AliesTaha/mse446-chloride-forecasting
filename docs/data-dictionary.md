# Data dictionary and output keys

Use this alongside `src/chloride/data.py` and the [worked visit](worked-visit.md). It describes the implemented frozen study. The raw source files and their exact checksums are listed in `docs/receipts/source-manifest.json`.

## Three different row types

1. **Source record:** one laboratory record in one input CSV. Identify it by `(source, source_record)`. Several records can describe the same visit.
2. **Clean visit:** one `(station, date)` after quality exclusions and duplicate resolution. The target is the median among the highest-priority accepted source records for that visit.
3. **Feature/prediction row:** one clean visit at an eligible station with at least three available prior visits. A clean visit can supply history without itself being a feature row. The primary feature file spans training, validation and test years; the primary prediction CSV contains only 2023–2025.

Counts at these levels are not interchangeable. A rejected source record is not a model error, and excluding initial no-history visits is not the same as rejecting their laboratory values.

## Primary-study row counts

These counts were reconciled against the generated primary ledger and feature file. Each reduction has a different meaning:

| Stage | Rows | Explanation |
| --- | ---: | --- |
| Chloride source records | 50,909 | Before quality, censoring, date and numeric checks. |
| Accepted source records | 50,571 | 338 excluded; overlapping reason counts are not added together. |
| Clean station/date visits | 50,425 | Duplicate aggregation reduces the count by 146. |
| Visits at eligible stations | 49,482 | 438 stations satisfy the training-history rule; 943 visits at other stations are outside the model cohort. |
| Feature rows | 48,168 | The first three visits at each of 438 eligible stations supply history but cannot themselves have three earlier values: 1,314 rows. |

The primary feature rows split into **30,664 training**, **6,874 validation**, and **10,630 test** visits. Refitting through 2022 combines training and validation rows after parameter selection.

There are 50,286 sole selected source records and 285 duplicate-median contributors. Those 285 records form 139 visits, so aggregation reduces the count by `285 - 139 = 146`, not 285. This particular primary snapshot has no lower-priority duplicate records; the implementation and fixture tests still cover that decision. Do not interpret `duplicate_rows_before_resolution` as the number of deleted rows: it counts all records participating in duplicate groups.

## Keys and metadata in feature files

| Field | Meaning | Role and handling |
| --- | --- | --- |
| `station` | Canonical monitoring-site key | String, never a numeric feature. Numeric source IDs are padded to 11 digits; allowed named sites use a `site-label:` namespace. Preserve leading zeros when reading CSVs. |
| `date` | Visit calendar date | Together with station, unique within each scenario. Known planned date at prediction time. |
| `target` | Chloride concentration, mg/L | Outcome, not a predictor. Finite and nonnegative. Primary excludes censored measurements; the half-limit sensitivity substitutes eligible censored values. |
| `censored` | Whether a retained visit uses censored information | Audit metadata, not a predictor. For duplicate aggregation it is the maximum flag among retained contributors. |
| `year` | Calendar year derived from date | Selects chronological fitting/validation/test partitions; not a numeric model input. |
| `season` | DJF, MAM, JJA or SON | Used by the seasonal median and seasonal evaluation. December is DJF; it retains its own calendar year. Not a separate feature in the ML matrix. |
| `history_date` | Date of the most recent available accepted visit | Explains the history cutoff and elapsed-days feature; not passed directly to the estimator. |

For CSV reads, use `dtype={"station": str}` and parse dates explicitly. For joins, use station **and** date, with a one-to-one check for prediction tables. Joining on station alone multiplies visits; joining on date alone mixes stations. A shared key does not by itself guarantee identical targets across censoring scenarios.

## The ten primary predictors, in estimator order

`FEATURES` in `data.py` is the authoritative order used for fitting and saved-model replay.

| Predictor | Units | Definition |
| --- | --- | --- |
| `lag1` | mg/L | Most recent available accepted chloride visit strictly before the target date. |
| `lag2` | mg/L | Second most recent available accepted visit. |
| `lag3` | mg/L | Third most recent available accepted visit. |
| `lag_mean` | mg/L | Arithmetic mean of these three values. |
| `lag_std` | mg/L | Sample standard deviation of the three values, with `ddof=1`. |
| `days_since` | days | Target date minus `history_date`; actual irregular elapsed time. |
| `latitude` | degrees | Station catalogue latitude; missing if absent or the station has conflicting coordinate entries. |
| `longitude` | degrees | Station catalogue longitude; same ambiguity handling as latitude. |
| `month_sin` | unitless | Frozen value of `sin(2*pi*(month-1)/12)`. |
| `month_cos` | unitless | Frozen value of `cos(2*pi*(month-1)/12)`. |

Missing coordinates do not remove a visit from the primary model cohort. Both model pipelines fit median imputation on fitting rows only; Ridge then standardizes those imputed predictors. The seasonal baseline does not use coordinates. Missing chloride values cannot become zero-valued lag measurements. There is no daily interpolation, forward-filled daily table, current-visit chemistry or station-ID encoding in these ten predictors.

## Scenario differences

| File suffix | Censoring | Historical availability | Fitting labels |
| --- | --- | --- | --- |
| `primary` | Exclude censored records | Strictly earlier visits | Refit through 2022 |
| `lag30` | Exclude censored records | At least 30 days old; an exactly 30-day-old visit is eligible | At refit, retain labels dated on or before December 2, 2022 |
| `censor_half` | Substitute half the documented detection limit for eligible censored records | Strictly earlier visits | Refit through 2022 |

Original station eligibility is fixed using at least 24 valid **primary** visits in 2010–2020. A sensitivity may have a different set of usable feature rows even with that fixed station list. Common-cohort evaluation joins keys explicitly instead of attributing a population change to a model improvement. Earlier-year exploratory folds derive station eligibility from their own fitting histories.

The values written in `predictions_<scenario>.csv` are in mg/L. `persistence` repeats lag1; `seasonal_median` uses fitting-history station/season medians, with the station median as fallback. `ridge` and `boosting` are fitted pooled estimators. Negative ML predictions are clipped to zero before saving and scoring. Prediction zeros therefore do not mean missing data.

## Reading the record-decision ledger

`results/record-decisions_<scenario>.csv` is at **source-record** level. `source_record` is a one-based data-record ordinal excluding the header, not necessarily a text-file line number. It retains raw numeric result (`reported`), detection-limit field (`limit`), qualifier text, method, source, normalized date/station and scenario target. In legacy files, `limit` is populated from RESULT; it is interpreted as a limit only when the qualifier establishes censoring.

| `decision` | Meaning |
| --- | --- |
| `excluded` | One or more quality/date/censoring/target rules rejected the record before duplicate resolution. |
| `selected` | The accepted record is the sole highest-priority contributor for its visit. |
| `duplicate_lower_priority` | Accepted by quality rules, but superseded by a higher-priority record for the same station/date. |
| `duplicate_median_contributor` | One of multiple tied highest-priority records contributing to the visit median. It is retained in aggregation. |

Priority is `2 * not_censored + verified_repeat`: uncensored records outrank censored ones, and an RRV verified-repeat flag breaks ties within those groups. Equal best-priority values are combined by median. This is a declared data-cleaning rule, not a claim that every duplicate is an erroneous measurement.

`exclusion_reasons` joins applicable labels with `|`: `rejected_quality`, `invalid_date`, `outside_study_years`, `censored_excluded`, and `invalid_target`. Reasons can overlap, so their counts need not sum to excluded rows. Lower-priority duplicates have no exclusion reason because quality rejection and duplicate ranking are separate decisions. A selected source record may still belong to an ineligible station or an initial no-history visit; selection does not guarantee a model row.

The companion `_by_station_year.csv` counts source records by station, year and decision. `coverage_<scenario>.csv` instead counts retained clean visits before eligibility and three-lag filtering. Use `features_<scenario>.parquet` to count actual feature rows.

## Weather pilot additions

The pilot preserves the original ten predictors and adds only:

| Field | Units | Definition |
| --- | --- | --- |
| `precipitation_sum_7d` | mm | Sum over calendar dates `d-8` through `d-2`, inclusive. |
| `temperature_mean_7d` | degrees C | Mean over the same seven dates. |

Both variables must have seven finite, accepted, unflagged daily observations; precipitation must also be nonnegative. `weather_complete` indicates this joint completeness. It is a cohort-selection field, not a model input. Missing or trace-flagged precipitation is not treated as zero. The daily precipitation measure includes water-equivalent snowfall; it is not a rain-only variable.

`climate_id` identifies the pinned nearest qualifying climate series, not a causal catchment match. Its join key with weather observations is `(climate_id, date)`. Full pilot selection, distance and availability assumptions are in `weather-extension-protocol.md`; the primary model does not acquire these weather fields.

## Where to inspect a result

- Feature matrix: `results/features_primary.parquet`.
- Forecasts and observed targets: `results/predictions_primary.csv`.
- Primary metrics, intervals and model/environment settings: `results/evaluation.json`.
- Verification outcome and scope: `results/verification.json`.
- Raw-record exclusions and duplicate decisions: `results/record-decisions_primary.csv`.
- Exploratory, historical-selection and weather summaries: their respective directories under `results/`.

The record ledger and source audits establish transformation provenance. Metrics establish performance on the declared evaluation cohort. Neither establishes laboratory accuracy, publication-time availability, ecological causation or deployment readiness.
