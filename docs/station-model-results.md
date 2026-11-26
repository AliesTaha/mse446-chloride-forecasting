# Station-specific versus pooled Ridge: exploratory results

The first clean run at revision `16e5479f65ed9e74f8420c81b829d36692b9ed40` followed the [committed protocol](station-model-protocol.md). It compared the same eight history/calendar predictors and the same rows for pooled Ridge, station-specific Ridge, persistence and the seasonal median. The source snapshot, common cohorts, features, baselines, raw/clipped outputs and metrics passed reconstruction. A fresh public-download Linux replay also passed; aligned predictions matched within the original tolerances. See `docs/receipts/station-model-linux-reproduction.json`.

Across **13,658 visits at 422 stations**, local Ridge achieved MAE **26.514 mg/L**, versus **36.861** for pooled Ridge, a 28.1% decrease. The seasonal median remained lower at **23.413**. These are descriptive results from already inspected years, not a replacement for the original hypothesis test.

| Forecast year | Common visits | Stations | Median MAE | Pooled Ridge MAE | Local Ridge MAE |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2016 | 2,818 | 369 | 24.850 | 37.294 | 27.992 |
| 2017 | 3,063 | 385 | 18.529 | 32.720 | 22.776 |
| 2018 | 3,312 | 406 | 22.978 | 33.182 | 23.141 |
| 2019 | 3,336 | 411 | 22.427 | 34.444 | 22.179 |
| 2020 | 1,129 | 371 | 37.265 | 64.945 | 55.678 |

All errors in this table are in mg/L. Local Ridge has lower MAE than pooled Ridge in each of the five years; the median beats local Ridge in four of five years. The slight local advantage over the median in 2019 is reported alongside every other year.

## MAE improvement does not imply improvement on every metric

Pooled Ridge RMSE is **146.278 mg/L**, compared with **148.996** for local Ridge. The median is lower at **117.091**. Local models improve average absolute error while some large misses remain influential; in 2020 their RMSE is 357.457 mg/L. Do not report a universal performance improvement from the MAE result.

Equal-station MAE is 31.539 for pooled Ridge, 21.731 for local Ridge and 19.405 for the median. This gives each represented station equal weight after combining its visits across years; it is not the same as averaging the five fold metrics.

Of 1,942 station/year groups, local Ridge improves MAE in 1,725, worsens it in 217, and has 0 numerical ties under the prespecified 1e-10 mg/L tolerance. These groups overlap in station identity and must not be treated as independent significance trials. Pooled Ridge clips 219 negative raw outputs to zero; local Ridge clips 86.

## Why a few local forecasts are so large

A post-inspection diagnostic selects the three largest local-Ridge squared errors in 2020. It independently reconstructs their targets and three preceding observations from the raw CSV files, refits the local estimators, and checks that the intercept plus standardized feature terms reproduces each saved prediction.

| Station | Observed chloride | Local prediction | Elapsed days | Fitting elapsed-day range | Elapsed-day linear term |
| --- | ---: | ---: | ---: | ---: | ---: |
| 06008200302 | 165.0 | 9,669.6 | 233 | 14–64 | +9,343.2 |
| 06006800102 | 75.6 | 4,339.6 | 245 | 15–119 | +3,617.9 |
| 06008000602 | 143.0 | 3,721.0 | 233 | 14–64 | +3,401.7 |

All three forecasts are dated October 21, 2020; concentrations and linear terms are in mg/L. Elapsed days is the only predictor outside its individual fitting range in these cases, and its positive term dominates the fitted prediction. The largest case alone contributes **62.6% of 2020 squared error** and **29.8% of squared error across all five years**. This helps explain why improved MAE coexists with worse RMSE.

These are deliberately selected difficult cases, not representative examples. Linear terms depend on the fitted scaling and correlated predictors; they describe the calculation, not causal or physical importance. Univariate ranges also do not measure joint novelty. The analysis establishes neither the cause of the sampling gaps nor laboratory accuracy. No observation is removed and no parameter is retuned. Bounds or nonlinear gap effects would require a separately designed future experiment.

The same diagnostic passed a fresh Linux replay, with all scientific fields matching the reference under the original tolerances (`docs/receipts/station-model-error-linux.json`). The frozen evidence is `docs/receipts/station-model-error-audit.json`; `scripts/audit_station_model_errors.py` reproduces it as part of the station-model runner.

## How common is gap extrapolation?

The [whole-cohort diagnostic protocol](station-gap-protocol.md) was committed before its execution, after the three large errors had been inspected. For every forecast, it compares elapsed days with the minimum and maximum among that station's fitting feature rows. Boundaries are included in the within-range group. All 13,658 forecasts and original predictions are retained.

| Gap relative to fitting range | Visits | Median MAE | Pooled Ridge MAE | Local Ridge MAE | Share of local squared error |
| --- | ---: | ---: | ---: | ---: | ---: |
| Below minimum | 229 | 22.089 | 37.074 | 21.286 | 0.23% |
| Within range | 13,033 | 23.585 | 36.461 | 24.883 | 56.93% |
| Above maximum | 396 | 18.517 | 49.879 | 83.236 | 42.84% |

Errors are in mg/L. Above-range gaps account for **2.90% of visits but 42.84% of local Ridge squared error**. This is not a universal long-gap penalty: local Ridge's above-range MAE is lower than its within-range MAE in 2016 and 2019, on just 19 and 10 above-range visits respectively.

| Forecast year | Above-range visits | All forecast visits | Above-range share of local squared error |
| --- | ---: | ---: | ---: |
| 2016 | 19 | 2,818 | 0.01% |
| 2017 | 15 | 3,063 | 0.97% |
| 2018 | 13 | 3,312 | 4.84% |
| 2019 | 10 | 3,336 | 0.03% |
| 2020 | 339 | 1,129 | 88.67% |

The concentration in 2020 qualifies the pooled finding. Stations, seasons and targets differ between groups; these observed associations do not isolate the causal effect of the gap or establish why monitoring was interrupted. A one-dimensional range is not a test of joint feature novelty. The seasonal median's strong above-range result also warns against treating the gap as universally difficult for every method.

`results/station-models/gap-coverage.csv` records each visit's bounds, membership and unchanged predictions. The companion JSON includes every group's metrics and error sums for each year and the pooled cohort, with empty-group errors represented as null. Counts and error sums must reconcile. The frozen reference is `docs/receipts/station-gap-coverage.json`; the station-model runner regenerates and compares it without refitting any additional model.

## Cohort and interpretation limits

The extra requirement of 24 feature-eligible fitting rows removes 156 forecast visits from the existing 13,814-visit earlier-year cohort. It is applied equally to every comparator. Unlike the original pooled Ridge, neither Ridge variant here receives coordinates. Consequently, compare methods within this experiment; a difference from an older table can also reflect these cohort and feature changes.

Separate station pipelines adapt both scaling and coefficients to local fitting history. Both use the fixed original alpha of 0.1. That does not make their effective penalty per observation equal, nor establish that either is optimally tuned. The result supports considering station-specific predictive structure in this setting; it does not prove that physical heterogeneity caused the error difference. No flow, catchment connectivity, transport equation or hierarchical pooling is modeled.

The forecast years and candidate design were inspected before this extension was proposed. No new untouched confirmation or hypothesis is claimed. Original 2023–2025 results remain frozen, and this supplement is not added to the timed main presentation.

## Reproduce and inspect

Run `bash scripts/reproduce_station_models.sh`, or use the complete `scripts/reproduce_all.sh` pipeline. The standalone command checks the official source snapshot, refits all models, reconstructs the declared evidence and compares it with `docs/receipts/station-model-summary.json`.

- `results/station-models/predictions.csv`: shared keys/targets, all eight predictors, fitting-row counts, raw and clipped Ridge outputs, and both baselines.
- `results/station-models/summary.json`: all five folds, eligibility counts, metrics, source revision and checksums.
- `results/station-models/verification.json`: actual verification status and scope.
- `results/station-models/error-audit.json`: source-checked replay and linear decomposition of three selected large errors.

The verifier reuses the established feature builder and does not independently refit Ridge. The reproduction command performs the refits. The protocol and tests check chronology, common cohorts, local station isolation, raw-to-clipped consistency and resistance to changed saved evidence. A successful replay establishes computation, not prospective performance or course dataset eligibility.
