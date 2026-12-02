# Video script

Slides 1–14 form the main presentation; slides 15–18 are optional appendices. Rehearse the timing and keep all three speakers visible and audible.

## Slide 1 — Forecasting chloride in Ontario streams (0:00–0:20)

Hi, we're Ali, Harini and Arfan. Our project asks whether recent measurements can predict chloride at a stream's next monitoring visit. I'll introduce the data and modelling approach, Harini will explain the main results, and Arfan will cover the additional experiments and conclusions.

## Slide 2 — Question and hypothesis (0:20–1:00)

The target is chloride concentration at an established station, conditional on the date of its next visit. A database can retrieve old measurements, but the new laboratory result does not exist yet. Forecasts could help prioritize sampling. The proposal requires boosting to reduce mean absolute error by at least five percent compared with the strongest historical or linear comparator, with a paired confidence interval excluding zero. We do not claim performance at new stations, or that a high predicted concentration proves ecological damage.

## Slide 3 — Official data and quality controls (1:00–1:50)

The download module verifies checksums for the official files. In data.py, separate adapters handle the legacy and modern schemas. Cleaning excludes unreliable, approximate, unknown-quality, and below-limit records from the primary analysis. Same-station, same-day duplicates are ranked by quality and then combined by median. From 50,909 chloride records, this leaves 50,425 visits. Eligibility requires at least 24 valid readings during the original training period, giving 438 eligible stations and 416 in testing. Every input row has an audit decision. Below-limit readings are never silently treated as zero; substitution is a separate sensitivity analysis.

## Slide 4 — Temporal evaluation (1:50–2:40)

The experiment module uses 2010 through 2020 for training, 2021 and 2022 for validation, and 2023 through 2025 for testing. Settings are selected using validation MAE, then frozen before final fitting through 2022. All four methods predict the same 10,630 test visits. Features contain only earlier observations at that station. An earlier test measurement can become history for a later forecast, but the models stay fixed. The main analysis assumes earlier laboratory results are available. A thirty-day-delay sensitivity examines that assumption. Tests alter future targets and verify that earlier features remain unchanged.

## Slide 5 — Features and models (2:40–3:35)

The ten predictors are three prior readings, their mean and sample standard deviation, elapsed days, two coordinates, and two cyclic month terms. Sample standard deviation uses a denominator of two for three readings. The first baseline repeats the last reading. The second uses the station's fitting-period seasonal median, with an overall station-median fallback. Ridge is a regularized linear model; histogram gradient boosting captures nonlinear interactions. Both ML models are pooled across stations. The model-building code fits imputation, and Ridge scaling, only on training data. Both original models optimize squared-error objectives, although settings are selected using validation MAE. That distinction motivates the later loss comparison. Harini will now explain how these models performed.

## Slide 6 — The median has the lowest test MAE (3:35–4:15)

Thanks, Ali. The evaluation code computes absolute errors on identical test rows. The station-season median achieves 22.50 milligrams per litre, versus 24.58 for boosting, 26.53 for the last reading, and 31.97 for Ridge. Boosting's MAE is 9.22 percent higher than the strongest comparator, so the proposed improvement hypothesis is not supported. A negative result is still useful: it shows that recent seasonal history provides a demanding benchmark, and that extra model complexity does not automatically improve the chosen objective.

## Slide 7 — Uncertainty and the choice of metric (4:15–5:00)

The bootstrap code resamples whole stations, preserving the pairing of model errors and the repeated visits within each station. With 2,000 replicates, the interval for median error minus boosting error is minus 3.63 to minus 0.57 milligrams per litre. That favors the median for MAE. Equal-station MAE also favors it. However, boosting has lower root mean squared error: 98.05 versus 104.90. Large errors and typical absolute errors therefore support different priorities. The bootstrap does not account for all spatial dependence or model-selection uncertainty, so this is a conditional comparison rather than a universal guarantee.

## Slide 8 — More detections, more false alarms (5:00–5:45)

The secondary evaluation thresholds regression predictions above 120 milligrams per litre, the Canadian long-term freshwater guideline. One exceedance does not establish prolonged exposure. Boosting detects 1,174 of the 1,434 test exceedances; the median detects 976. Boosting raises 313 false alarms, compared with 146. That means 198 additional detections at the cost of 167 additional false alarms. The plotted recall and precision make the tradeoff visible. A sampling decision needs explicit costs for missed high concentrations and unnecessary follow-up visits.

## Slide 9 — Earlier-year comparisons are exploratory (5:45–6:10)

We also checked earlier years and a different training loss. The backtest module forecasts 2016 through 2020 with expanding fitting histories and separately determined station eligibility. The median beats both squared-error and absolute-error boosting in every fold. These settings came from later validation years, so this is exploratory. Arfan will explain the classifier and sensitivity checks.

## Slide 10 — A classifier changes the detection tradeoff (6:10–6:50)

Thanks, Harini. The TA suggested predicting exceedances directly. In run_fold, the classifier learns a binary label: whether concentration exceeds 120 milligrams per litre. Predict_proba gives a score, and a fixed threshold of 0.5 produces an alarm. The chart compares all methods on the same earlier-year visits. Against thresholded squared-error regression, the classifier produces 114 fewer false alarms but misses 11 more events. It offers a different cost tradeoff, not an unconditional improvement. No threshold was selected using these outcomes.

## Slide 11 — Availability and censoring sensitivity (6:50–7:30)

The sensitivity code delays both available history and fitting labels by thirty days. Boosting MAE rises to 26.83, showing that result availability matters. A separate half-limit analysis substitutes hypothetical values for censored or trace readings. The chart compares all three scenarios on the same uncensored visits; the full substituted-label cohort is reported separately. This prevents cohort changes from masquerading as model effects. The median remains the strongest MAE comparator. These substitutions do not recover unknown concentrations, and neither sensitivity is used to retune the primary model.

## Slide 12 — Code: find only available history (7:30–8:15)

This is the feature builder's actual indexing logic. Dates are sorted within a station. The cutoff subtracts the availability delay. At zero delay, searchsorted uses the left boundary, excluding today's measurements. With a positive delay, the right boundary permits a result exactly old enough. Subtracting one selects the latest eligible reading; an index of at least two ensures three readings exist. Reproduction runs download, cleaning, frozen evaluation, verification, report generation, and tests. Fresh Linux and extracted-archive runs passed, including the separate exploratory and physical-audit commands. That verifies computation, not every scientific assumption.

## Slide 13 — Conclusion and next research steps (8:15–8:45)

The seasonal median is the strongest tested benchmark for average absolute error. Choosing an event detector requires costs for misses and false alarms. The primary models omit physical drivers. Further work needs validated river matching and prospective availability checks. The broader lesson is to test strong baselines and choose metrics that match the monitoring decision.

## Slide 14 — Team contributions (8:45–9:30)

To close, here's how we divided the project. I handled the overall project direction, data preparation, and primary modelling pipeline. Harini handled model evaluation, uncertainty analysis, and interpretation of the results. Arfan handled the classifier and sensitivity analyses, reproducibility, and the discussion of limitations. These parts come together in our main conclusion: the seasonal median was the strongest tested benchmark for mean absolute error, while boosting offered a different tradeoff for detecting high concentrations. Thank you for watching.
