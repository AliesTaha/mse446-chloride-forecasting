# Understanding and explaining the project

This guide is for the group to read alongside the code and generated results. Use [the experiment map](experiment-map.md) to locate each comparison and its population. It does not substitute for running the pipeline or checking the claims. Speaking assignments and actual contributions are separate.

## The prediction task

One example is one station visit. The target is that visit's measured chloride concentration. The predictors contain information from earlier visits, the station's coordinates, and the current visit date. We know the planned date at prediction time; we do not know the new laboratory measurement. The intended population is established monitoring stations, not new stations.

The data are irregularly sampled. “Previous reading” means the last valid observed visit, not yesterday or last month. The elapsed-days predictor tells the model how old that information is. Performance is measured only at observed visits and cannot establish what happened between them.

## A small worked feature example

Suppose a station has earlier valid readings of 10, 20, and 30 mg/L, collected on January 1, February 1, and March 1. A new visit is planned for April 1.

- lag1 = 30, lag2 = 20, lag3 = 10 mg/L.
- lag_mean = (30 + 20 + 10) / 3 = 20 mg/L.
- lag_std uses the sample standard deviation: sqrt(((30−20)^2 + (20−20)^2 + (10−20)^2) / 2) = 10 mg/L.
- days_since = 31 days from March 1 to April 1.
- Month is encoded as sine and cosine so December and January remain neighbors around the annual cycle.

The April measurement is never included in these features. Under the 30-day delay scenario, the March 1 reading is available by April 1. A March 20 reading would not yet be available, even if it appears earlier in the file. The feature builder finds eligible historical dates rather than relying on row order.

For a source-backed example with real predictions and a reproducible inspection command, see [One real visit](worked-visit.md). It includes a negative Ridge output before clipping and reconstructs the seasonal baseline.

## Follow the pipeline

1. `download.py`: read the pinned official resource manifest. Check a cached file's SHA-256 or download to a temporary file and verify it before publishing it. A changed source is an error, not an invitation to silently replace the study data.
2. `data.py`: read bounded chunks, identify chloride, adapt the pre/post-March-2021 schemas, normalize station keys, interpret quality codes, and retain source-record ordinals. Apply the declared censoring rule and resolve duplicate station/date observations. Export an audit explaining every record's disposition.
3. `data.py`: choose stations from the original training history and build features using strictly earlier dates. In the backtests, derive eligibility independently in each fold.
4. `experiment.py`: fit the historical baselines and preprocessing/model pipelines. Validation selects only the small declared parameter grid. Frozen evaluation refits through 2022 and scores 2023–2025. The fitted estimators do not learn from test labels; earlier observed test labels may become later historical features.
5. `experiment.py`: compute errors, exceedance decisions, seasonal breakdowns, and paired station-bootstrap differences. The uncertainty unit is a station, not a visit.
6. `verify.py`: check artifact hashes, recompute scientific summaries from saved predictions, and compare with the committed receipt. Code and environment provenance can change; scientific outputs must match within the stated tolerance. `provenance.py` distinguishes a checkout from an exported archive and records when revision information is unavailable.
7. `report.py`: build the report and figures. `backtest.py` and `diagnostics.py` write the exploratory extensions separately.
8. `historical_selection.py`: select settings separately using each forecast year's immediately preceding validation year. `verify_historical_selection.py` checks the recorded grids, winners, chronology, cohorts and metrics against the reference. This extension preserves the original experiment.
9. `scripts/audit_prediction_sources.py`: independently read the source CSVs, reconcile every primary target, and reconstruct the historical features behind the twelve largest boosting errors. This checks the data transformation; it cannot certify the laboratory measurements.

## Why these baselines?

Persistence asks whether a new model can improve on simply repeating the latest measurement. The seasonal median asks whether long-run station-specific seasonality already provides a strong forecast. A median is a natural comparator for absolute error: in a fixed sample, a median minimizes the sum of absolute deviations.

The seasonal baseline has station-specific information that the pooled ML models only represent indirectly through coordinates and historical values. This is a meaningful design difference, not proof that every ML approach is inferior. The later local-Ridge supplement tests one station-specific alternative on a different, explicitly matched earlier-year cohort; it is described below. The original study tests these implementations and features, not all possible algorithms.

The original median is fitted on rows that already have sufficient history for the feature matrix. A separate exploratory sensitivity permits all valid historical visits. This distinction is disclosed instead of silently changing the original comparator after seeing its performance.

## Why the lag mean needs careful interpretation in Ridge

The lag mean is `(lag1 + lag2 + lag3) / 3`. It is useful as an explicit summary for a tree model, but it supplies no new linear direction beyond those three lags. In an unpenalized linear expression, a coefficient on the mean can be distributed equally among the three lag coefficients. Standardizing the predictors changes the weights in that relation, not the underlying redundancy.

Ridge still has a well-defined solution with a positive penalty. However, its objective penalizes coefficients in the chosen feature representation. Adding or removing a redundant column can change the effective penalty on the same predictive function, so it can change predictions even though the information is unchanged. Coefficients and the large-error linear terms therefore depend on the representation; they are not independent physical effects.

Here is a teaching example, not another chloride experiment. With observations `x = [-1, 1]`, `y = x`, and alpha 1, one predictor gives coefficient 2/3. Duplicating the same predictor gives coefficients 0.4 and 0.4, hence an effective coefficient of 0.8. For an effective coefficient `c`, splitting it equally over two identical columns halves the sum of squared coefficients, from `c²` to `c²/2`.

```bash
uv run python - <<'PYCODE'
import numpy as np
from sklearn.linear_model import Ridge

x = np.array([[-1.0], [1.0]])
y = x[:, 0]
one = Ridge(alpha=1.0).fit(x, y)
duplicated = Ridge(alpha=1.0).fit(np.column_stack([x[:, 0], x[:, 0]]), y)
print("One predictor at x=1:", one.predict([[1.0]])[0])
print("Duplicated predictor at x=1:", duplicated.predict([[1.0, 1.0]])[0])
# Approximately 0.666667 and 0.8, respectively.
PYCODE
```

This example does not establish that redundancy caused the original Ridge error. The declared ten-feature study and eight-feature station comparison remain unchanged. A reduced-feature Ridge comparison would be a different, explicitly disclosed experiment; the existing boosting ablations cannot answer that Ridge-specific question.

## Why can MAE and RMSE disagree?

MAE averages error magnitudes. RMSE squares each error before averaging, then returns to concentration units by taking a square root. A few large misses can therefore influence RMSE much more strongly. A model can improve the most extreme misses while becoming slightly worse on many ordinary visits.

Both original ML estimators optimize squared-error objectives, even though the validation selection criterion is MAE. The exploratory absolute-error booster addresses that mismatch. It improves boosting in the earlier-year checks but still does not beat the seasonal median there. That is an observed result for the declared settings, not a universal theorem about boosting.

## What does the bootstrap interval mean?

Each replicate samples station IDs with replacement and includes all paired errors from each selected station. We divide the sum of paired error differences by the corresponding number of visits. This preserves within-station dependence and the original visit-weighted estimand.

The reported difference is comparator MAE minus boosting MAE. Positive values favor boosting. Negative values favor the comparator. The original median comparison interval is entirely negative, so it does not support the proposed boosting improvement. Stations can still be spatially correlated; station resampling does not resolve that limitation. The interval also does not account for every possible model-selection decision.

### A hand-checkable bootstrap example

This is a teaching example, not another study result. Suppose station A has one visit where the two models have equal absolute error, and station B has three visits where the comparator's absolute error is 10 mg/L larger. Across all four visits the difference is `(0 + 10 + 10 + 10) / 4 = 7.5 mg/L`. Giving each station equal weight would instead produce 5 mg/L, which answers a different question.

A bootstrap replicate draws two stations with replacement. There are four equally likely ordered draws:

| Draw | Included visits | Paired mean error difference |
| --- | ---: | ---: |
| A, A | 2 | 0 mg/L |
| A, B | 4 | 7.5 mg/L |
| B, A | 4 | 7.5 mg/L |
| B, B | 6 | 10 mg/L |

The code keeps each station's visits together, preserves the pairing of model errors, and divides by the number of visits in that replicate. It does not average station means or resample individual visits as if independent. An analytical regression test checks the 7.5 mg/L point difference, interval endpoints, row-order invariance and invariance to duplicating every visit. The example verifies the weighting logic; it does not remove the real study's spatial-dependence limitation.

### How much does the simulation seed affect that interval?

A later numerical audit specified seeds 446–455 with 2,000 replicates each, plus 100,000 replicates at seed 446, before executing those runs. Every specified interval stayed below zero. Across the ten short runs, lower endpoints ranged from -3.686 to -3.525 mg/L and upper endpoints from -0.682 to -0.557 mg/L. The long run gave [-3.587, -0.621], versus the original [-3.626, -0.566].

This checks simulation variation conditional on the same observed station blocks. It does not add independent observations, repair spatial dependence or justify selecting a favorable seed. The original interval remains the reported primary result. Run `uv run python scripts/audit_bootstrap_monte_carlo.py` after primary reproduction; the protocol and every specified result are saved in `docs/receipts/bootstrap-mc-protocol.json` and `docs/receipts/bootstrap-monte-carlo.json`. This optional diagnostic is not part of the eight-stage runner.

## Concentration prediction versus event prediction

Thresholding a regression prediction at 120 mg/L produces an event decision. It does not produce a calibrated probability. The dedicated classifier produces a probability-like score, uses a fixed 0.5 decision threshold, and has separate probability metrics. Compare these methods on identical visits and include both missed events and false alarms.

A single reading above the long-term guideline is an observation, not proof of chronic exposure or ecological harm. A monitoring deployment would require operational validation and a clear cost for missed events relative to extra sampling.

## A cost example for the event-detection tradeoff

This is arithmetic on the already inspected confusion counts, not another experiment or a selected operating threshold. Suppose a false alarm costs one arbitrary unit and a missed exceedance costs `r` units, with `r >= 0`. Ignore other costs for this illustration. The total is `false positives + r × false negatives`.

| Primary method | False alarms | Missed events | Cost at r = 0.5 | Cost at r = 1 | Cost at r = 2 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Seasonal median | 146 | 458 | 375.0 | 604 | 1,062 |
| Persistence | 273 | 287 | 416.5 | 560 | 847 |
| Ridge | 312 | 286 | 455.0 | 598 | 884 |
| Boosting | 313 | 260 | 443.0 | 573 | 833 |

For these four fixed primary decisions, the least observed cost is:

- Seasonal median when `r < 127/171`, approximately 0.743.
- Persistence between `127/171` and `40/27`, approximately 0.743–1.481.
- Boosting when `r > 40/27`, approximately 1.481.

The adjacent methods tie at each boundary. Ridge is never the minimum among these four under this particular two-error cost model. For example, the persistence/boosting boundary solves `273 + 287r = 313 + 260r`, giving `r = 40/27`. Comparing only boosting with the median would miss the intermediate range where persistence is cheaper.

The earlier-year classifier comparison is a different cohort. Against thresholded boosting alone, the classifier removes 114 false alarms but adds 11 misses, so its cost difference is `-114 + 11r`. Its observed cost is lower for `r < 114/11`, approximately 10.36. This is only that pairwise comparison, not a claim that it beats every earlier-year baseline.

These are hypothetical error costs, not measured monitoring costs. They omit sampling capacity, uneven consequences, true-positive benefits and uncertainty in future error rates. The observed thresholds remain concentration greater than 120 mg/L and classifier score at least 0.5; no threshold is optimized using these calculations. Do not interpret the arithmetic boundaries as concentration thresholds or deploy them as validated policy. Source counts and derived values are recorded in `docs/receipts/event-cost-arithmetic.json`.

## Questions the group should be able to answer

- What information is available immediately before the visit, and what is unavailable?
- Why is a random row split inappropriate here?
- Why may an earlier test measurement be used for a later test feature without retraining the model?
- How is station eligibility prevented from depending on future observations?
- How are censored readings, approximate results, and unreliable measurements distinguished?
- Which duplicate rule is used, and where can a specific decision be inspected?
- Why does the median baseline deserve serious consideration?
- What does a negative comparator-minus-boosting interval mean?
- Why can lower RMSE coexist with higher MAE?
- Why are permutation importance rankings not causal explanations?
- What did the dedicated classifier trade away to reduce false alarms?
- Why are the earlier-year extensions exploratory even though their forecast years are chronological?
- Which TA suggestions were implemented, and which remain limitations or future work?
- What did each person actually review, implement, reproduce, or explain?

If any answer is unclear, trace one station through the exported data and inspect its features and predictions before recording. Do not claim work or understanding merely because it appears in a generated script.

## Why the calendar values are fixed

Sine and cosine encode month around a circle. The original experiment calculated twelve values, one per month. A Linux reproduction differed from macOS by one floating-point rounding unit for a few entries, even though all source data and every other feature were identical. The code now uses those twelve original values as a fixed lookup. This preserves the frozen data bytes and original experiment on both architectures; it is not an outcome-driven feature change. The near-zero entries are retained intentionally rather than rounded after test inspection.

## Two different earlier-year comparisons

The original exploratory backtest holds settings fixed at the choices selected using 2021–2022. A 2016 prediction therefore uses a model fitted to earlier observations but a parameter choice informed by later years. That is useful for describing how a fixed configuration behaves across periods; it is not a historically deployable selection procedure.

The additional selection audit changes that one choice. For a 2016 forecast, it fits candidate models through 2014, chooses the lowest validation MAE on 2015 visits, and refits the winning settings through 2015 before predicting 2016. Each fitting window determines its own eligible stations. A station newly eligible at outer refit can enter the outer cohort even if it was not eligible for inner model selection; selection evaluates pooled settings, not a separate setting for each station.

Both comparisons must contain the same outer station/date/target rows. Otherwise a lower error could simply reflect an easier evaluation population. The code checks that identity before comparing metrics. Earlier-only selection improves pooled boosting MAE from 29.92 to 28.30 mg/L, while the median remains at 23.40. These are retrospective descriptive results: earlier-only fitting does not undo the later knowledge used to design the features and candidate grid.

For rehearsal, explain why changing the last forecast target cannot change a selected configuration or that visit's prediction. Then explain the distinct case of an earlier forecast target: once observed, it may legitimately become a historical feature for a later visit. Neither case permits refitting the frozen estimator during the forecast year.

## Weather pilot: follow one complete window

This is supplementary material for understanding report Appendix E. It is not an extra segment already budgeted into the ten-minute main narration.

The weather extension has three stages. `weather_data.select_pilot` ranks sites by their 2010–2015 observation counts and fixes nearest qualifying climate matches before looking at model performance. `add_weather_windows` creates two predictors from complete prior-day windows. `weather_experiment.run_fold` fits the baseline and two boosting variants on identical rows; `verify_weather` checks saved rows, coverage, baseline values and metrics against reconstructed inputs and the frozen result.

For a chloride visit on **January 10**, the window uses **January 2–8**, inclusive. January 9 and January 10 are excluded. The day gap accommodates the fact that a climate observation date can include the following morning, but historical publication time is still an assumption.

| Observation date | Precipitation, mm | Mean temperature, degrees C | Included? |
| --- | ---: | ---: | --- |
| January 1 | 1 | -3 | No: before the seven-day window |
| January 2–8 | 2, 3, 4, 5, 6, 7, 8 | -2, -1, 0, 1, 2, 3, 4 | Yes: all seven dates |
| January 9–10 | Any values | Any values | No: too recent |

The two predictors are **35 mm** precipitation and **1 degree C** mean temperature. This is a hand-calculable teaching example used in the tests, not a recorded environmental event. Changing January 9–10 values to extreme numbers cannot change either predictor. Removing January 3, flagging its precipitation, or making either accepted measurement missing makes the entire window incomplete. It does not become a shorter average or a zero-rain day.

Within each annual fold, a station needs at least 24 weather-complete fitting rows. The fold needs 100 fitting rows and two stations in each of the fitting and forecast cohorts. Eligibility uses fitting history; additional forecast observations cannot rescue insufficient fitting history. In a test, changing every forecast target leaves all three models' predictions unchanged while changing their measured errors.

Both boosting versions use the same fixed structural settings and the same fitting/forecast rows. The weather version adds only the two summaries. This isolates that feature addition within the selected cohort. It does not isolate the effect of adding weather to the original full population: only 359 of 1,846 matched rows had complete windows, and the five-year forecast comparison contains 179 visits at four sites.

For this pilot, `weather_minus_history_mae` means weather-model MAE minus original-feature boosting MAE. **Negative favors weather; positive favors the original features.** This direction differs from the primary comparator-minus-boosting interval, so always name the subtraction. The pooled difference is +0.166 mg/L, with mixed annual results. It provides no consistent improvement here; it does not establish that weather is harmful or that hydrology is irrelevant. The seasonal median remains better on this identical subset.

A useful rehearsal question is: “Why did we retain the sparse result instead of switching to a weather station with better observed coverage?” The answer is that station selection and the 25 km rule were fixed before this extension ran. Switching after inspecting outcomes would define a new experiment requiring its own disclosed protocol. More complete, representative data and reviewed spatial matching remain valid future work.


## Reading the run output

Each model-fitting stage prints a small error table. MAE and RMSE are both in mg/L; the rounded terminal values are for reading, while the JSON receipts retain full precision. Fold headings name the forecast year and cohort size. Do not compare rows from different cohorts as if only the model changed.

- `results/evaluation.json`: frozen primary test and its two sensitivities, including shared-cohort comparisons and paired station intervals.
- `results/exploratory/earlier-year-summary.json`: fixed-setting earlier-year models, ablations and event decisions.
- `results/historical-selection/summary.json`: earlier-only parameter selection, every candidate trial, selected settings and comparison with the fixed-setting forecasts.
- `results/station-models/summary.json`: matched pooled/local Ridge comparisons and fitting-history gates.
- `results/weather/summary.json`: the restricted complete-case pilot, yearly coverage gates and weather-minus-history differences.

A printed table indicates that a fit reached scoring. The full runner must still exit successfully after its verification commands. For a skipped weather fold, read its coverage status; a skipped fit has no measured error and must not be treated as a zero-error result.

Report generation is another separate step. `results/report-sources.json` records 17 numeric input hashes, the report builder revision, and hashes of the PDF, prose and figures. `scripts/verify_report.py` checks that the committed delivered PDF, current builder and 11 committed extension inputs agree with the saved build receipt. Generated primary inputs are verified by the scientific replay rather than required to preserve old run-provenance bytes. That check catches a stale export; it does not review the reasoning or the group's video.


## Station-specific versus pooled Ridge

This supplementary comparison uses eight shared history/calendar predictors. Coordinates are excluded from both variants, because they are constant inside a station. The pooled pipeline fits all eligible station histories together. A local pipeline fits only one station's history, including its own imputer and scaler. Both then forecast the same common station/date rows. Each station needs 24 fitting feature rows; having many future visits cannot rescue a short fitting history.

The numerical Ridge alpha stays at the original 0.1. Ridge minimizes a sum of squared errors plus a coefficient penalty. Dividing that objective by the fitting sample count changes the penalty to alpha divided by that count. Thus equal alpha with different local/global sample sizes does not mean equal regularization per observation. Local scaling also differs. This compares two specified fitting procedures, not a perfectly isolated causal effect of pooling.

Local Ridge lowers MAE from 36.86 to 26.51 mg/L on the common 13,658 visits, but the median remains lower at 23.41. Local Ridge's RMSE is slightly worse than pooled Ridge's. Explain both facts when discussing the result. There is no new parameter search, untouched confirmation or transport-physics model.

The station-isolation test changes station B's fitting labels and requires station A's local forecasts to stay unchanged. The temporal test changes the last forecast target and requires all forecasts to stay unchanged. These are useful correctness checks, not evidence of prospective accuracy. See `docs/station-model-results.md` and report Appendix F.

The station-model runner also executes `scripts/audit_station_model_errors.py`. This selects the three largest 2020 local squared errors, independently reconstructs their raw CSV targets/history, refits those local pipelines and reconciles the intercept plus standardized coefficient terms with saved predictions. Its elapsed-day extrapolation finding explains selected failures; it neither removes them nor demonstrates physical causation. The frozen diagnostic is `docs/receipts/station-model-error-audit.json`.
