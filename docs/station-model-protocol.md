# Exploratory station-specific versus pooled Ridge comparison

Status: specified before running this extension, after the original test and earlier-year results were inspected. This is a retrospective comparison prompted by the TA's concern about pooling physically different monitoring stations. It is not untouched confirmation, a replacement for the frozen study, or a test of all ways to model station heterogeneity.

## Question and common inputs

Compare one pooled Ridge pipeline with separate Ridge pipelines fitted independently at each station. Both use the same eight predictors: lag1, lag2, lag3, lag mean, lag sample standard deviation, days since the latest available visit, month sine and month cosine. Exclude coordinates from both variants: coordinates are constant within a station, and retaining them only in the pooled model would change the feature set as well as the pooling strategy.

Each pipeline fits its own median imputer and standard scaler using only its fitting rows, then Ridge with alpha 0.1, the original pooled model's selected alpha. No parameter search is conducted. This later-selected fixed alpha makes the extension descriptive. Identical numeric alpha does not imply identical effective regularization per observation at different fitting sample sizes; local versus pooled scaling also differs. The contrast is between these complete fitting procedures, not an isolated causal effect of pooling or a claim that either is optimally tuned.

Include persistence and the station-season median as context. The median uses the same feature-eligible fitting rows as the two Ridge procedures, with station-only fallback for missing seasons. Clip negative Ridge outputs to zero before scoring, as in the original study. Report the number of clipped predictions for each Ridge variant.

## Chronology and common cohorts

Use the five existing expanding folds: fit through 2015–2019 and forecast 2016–2020, respectively. First call the existing temporal-fold builder, which chooses stations using at least 24 valid fitting-period visits and constructs strictly historical features. Then require at least 24 **feature-eligible fitting rows** at a station for this extension; this extra gate avoids fitting a separate eight-predictor model to fewer than 24 rows. This is a modeling rule, not a guarantee of adequate statistical power.

Apply that same station set to pooled fitting, every station-specific fit, the median baseline and all forecasts. Do not use forecast targets or forecast counts to rescue a station that fails the fitting gate. Retain eligible fitting stations with no forecast visit in pooled fitting; station-specific fits are needed only for stations being forecast. Report counts before and after the extra fitting gate so this subset cannot be confused with the existing earlier-year cohort.

All four methods must predict exactly the same `(station, date, target)` rows within a fold. Earlier forecast-year measurements may become history for later visits, but the estimators remain fixed throughout each forecast year. Changing a last forecast target must not change any predictions. Changing another station's fitting targets must not change a local station model's predictions when its own inputs are unchanged.

## Outputs and interpretation

Save every forecast and the common eight-feature order under `results/station-models/`. Report each year's sample/station counts, fitting counts, MAE, RMSE, equal-station MAE and clipped-prediction counts. Report pooled descriptive scores from all saved predictions and the number of station/year groups where local Ridge improves, ties or worsens MAE versus pooled Ridge. Paired station/year MAE differences within 1e-10 mg/L are counted as numerical ties, not practical equivalence. Stations recur across years; neither folds nor station/year groups are independent trials.

Verify chronological separation, station eligibility, exact common forecast keys/targets, finite nonnegative predictions, baseline reconstruction and every saved metric. Preserve a committed reference only after the first clean execution, and compare subsequent replays with the ordinary numeric tolerances. Cross-station isolation and forecast-target perturbation require small meaningful tests before running the real fits.

Do not filter unfavorable stations after inspecting outcomes, change alpha after inspecting results, report a favorable fold alone, or use the comparison to claim that geographical differences cause a measured error change. Per-station linear models do not implement upstream/downstream flow, contaminant-transport physics or a hierarchical model. Keep this extension supplementary until its usefulness and presentation budget have been reviewed.
