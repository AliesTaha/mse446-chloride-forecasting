# One real visit, from source records to prediction errors

This is a rehearsal example from the frozen primary test. It is the first held-out row after sorting by station ID and visit date, so the choice did not use its prediction error. A single visit is not representative of the study. Full-precision values, source-record details and input hashes are saved in `docs/receipts/worked-visit.json`.

## What is being predicted?

At station **01010400202**, a visit is planned for **May 17, 2023**. The forecast is conditional on that known date. The new laboratory result is **3.46 mg/L**; that number is withheld from the predictors and used afterward to calculate errors.

The three most recent accepted historical visits are:

| Role | Date | Chloride, mg/L | Source data-record ordinal |
| --- | --- | ---: | ---: |
| lag1 | October 25, 2022 | 6.54 | 234309 |
| lag2 | September 20, 2022 | 6.41 | 215108 |
| lag3 | August 17, 2022 | 6.24 | 200776 |
| Evaluation target | May 17, 2023 | 3.46 | 287569 |

All four records are in the pinned `PWQMN_March22_2021-2024.csv`. An ordinal counts data records after the header; it is not a physical text-line number. The independent CSV reader found a single accepted record for each visit, with mg/L units, method E3016 and blank qualifier fields. No duplicate aggregation was needed for these four values. This establishes agreement with the source snapshot, not independent laboratory accuracy.

## Construct the ten predictors

The three lag values produce a mean of **6.396667 mg/L** and a sample standard deviation of **0.150444 mg/L**. The standard deviation divides the sum of squared deviations by `3 - 1`, not by 3. The latest accepted reading is **204 days** old. This is an irregular visit history, not a daily or monthly time series with filled gaps.

The station coordinates are latitude **48.48247952**, longitude **-89.18801899**. May is represented by sine **0.8660254038** and cosine **-0.5**, using the frozen month lookup. Those two calendar values plus coordinates, three lags, their mean and standard deviation, and elapsed days make ten predictors. Neither the target value nor the station ID is a predictor for Ridge or boosting.

The primary models assume historical results are available before this visit. The separate 30-day sensitivity examines delayed availability. There is no evidence here that verifies actual publication timestamps.

## Reconstruct the seasonal baseline

May belongs to MAM (March–May). The baseline uses this station's **18 feature-eligible MAM fitting rows through 2022**. Their sorted values are:

```text
2.50, 2.80, 2.83, 3.00, 3.00, 3.10, 3.40, 4.00, 4.20,
4.20, 4.30, 4.41, 4.60, 5.10, 5.35, 5.50, 8.20, 9.00
```

For 18 observations, the median is the average of positions 9 and 10: `(4.20 + 4.20) / 2 = 4.20 mg/L`. The 2023 target is not one of these fitting values. This is the original feature-eligible baseline definition; the all-history alternative belongs to a separately labeled exploratory comparison.

## Calculate the errors

| Method | Forecast, mg/L | Absolute error against 3.46 mg/L |
| --- | ---: | ---: |
| Persistence | 6.540 | 3.080 |
| Station-season median | 4.200 | 0.740 |
| Ridge | 0.000 | 3.460 |
| Gradient boosting | 8.423 | 4.963 |

Persistence repeats lag1. Ridge's raw output is approximately **-6.2396 mg/L**; the documented nonnegative postprocessing clips it to zero. Zero is a model output here, not a missing measurement or a true zero concentration. The saved model was reloaded after artifact verification to check this value. Boosting's prediction is positive and needs no clipping for this visit.

The median has the lowest error on this particular visit. The project conclusion comes from all 10,630 held-out visits and the declared uncertainty analysis, not this example. The inputs explain what the models received; they do not establish why each learned model produced its output or identify causal physical drivers.

## Inspect it after running the project

Run the following from the project root after `bash scripts/reproduce.sh`. This reads the generated feature and prediction files; it does not load model binaries or refit models.

```bash
uv run python - <<'PY'
import pandas as pd
from chloride.data import FEATURES

station, date = "01010400202", pd.Timestamp("2023-05-17")
features = pd.read_parquet("results/features_primary.parquet")
predictions = pd.read_csv(
    "results/predictions_primary.csv", dtype={"station": str}, parse_dates=["date"]
)
visit = features.loc[features.station.eq(station) & features.date.eq(date)]
forecast = predictions.loc[predictions.station.eq(station) & predictions.date.eq(date)]
assert len(visit) == len(forecast) == 1
fitting = features.loc[
    features.station.eq(station) & features.year.le(2022) & features.season.eq("MAM")
]
print(visit[["station", "date", "target", *FEATURES]].to_string(index=False))
print(forecast.to_string(index=False))
print("MAM fitting rows:", len(fitting), "median:", fitting.target.median())
PY
```

For source-level reconciliation across the entire cohort, use `scripts/audit_all_history.py` through the full reproduction command. The snippet above is a reading aid, not a replacement for that independent audit.

## When the seasonal fallback is actually used

The same station, **01010400202**, is visited on **December 12, 2023**. December belongs to DJF. There are no feature-eligible DJF fitting rows for that station through 2022, so the baseline uses its overall station median. It does not borrow another station's winter data or use the 2023 observation.

There are **77 fitting targets** across the available seasons. Sorting them puts **4.90 mg/L** at position 39, the middle observation. The resulting forecast is 4.90 against a measured 7.44, giving an absolute error of **2.54 mg/L**. This is the first fallback after sorting by station and date, not an example selected for favorable error. The complete sorted fitting values are in `docs/receipts/primary-baseline-audit.json`.

An independent calendar mapping and Python's standard-library `statistics.median` exactly reproduce all **10,630** saved primary baseline predictions. The station-median fallback is used on **45 visits at 33 stations**, all in DJF. Those counts describe this frozen dataset, not a rule that only winter can require fallback.

Reproduce the audit after the primary run:

```bash
uv run python scripts/audit_primary_baseline.py
```

It first verifies the primary artifact hashes and results, then checks every saved season and baseline value using the feature-eligible fitting rows. It writes `results/primary-baseline-audit.json`, including every fallback key and this example's fitting values. This is independent baseline arithmetic on verified features; raw-source reconstruction is a separate audit. The full exploratory runner includes both.
