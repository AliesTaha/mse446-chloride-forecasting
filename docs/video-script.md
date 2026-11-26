# Ten-minute video script — draft for group rehearsal

Slides 1–13 are the main presentation. Slides 14–17 are optional supporting material, not extra narration within the ten-minute target. The times below are a rehearsal plan, not a measured recording. Allow the last minute for the group's own AI reflection and contribution summary. All members must appear visibly and speak; assign speaking parts yourselves. Speaking assignments do not establish project contributions.

Read the code walkthrough before recording. The first-person narration below is a script for presenting the group project, not a claim that any member independently wrote AI-assisted code. Complete the disclosure accurately and only describe checks the group has actually performed.

## Slide 1 — Forecasting chloride in Ontario streams (0:00–0:20)

Can recent measurements predict chloride at a stream's next monitoring visit? We compare historical baselines with machine learning using Ontario's monitoring network. The main finding is that a station-and-season median gives the lowest average absolute error. More complex models offer different tradeoffs, rather than a universal improvement.

## Slide 2 — Question and hypothesis (0:20–1:00)

The target is chloride concentration at an established station, conditional on the date of its next visit. A database can retrieve old measurements, but the new laboratory result does not exist yet. Forecasts could help prioritize sampling. The proposal requires boosting to reduce mean absolute error by at least five percent compared with the strongest historical or linear comparator, with a paired confidence interval excluding zero. We do not claim performance at new stations, or that a high predicted concentration proves ecological damage.

## Slide 3 — Official data and quality controls (1:00–1:50)

The download module verifies checksums for the official files. In data.py, separate adapters handle the legacy and modern schemas. Cleaning excludes unreliable, approximate, unknown-quality, and below-limit records from the primary analysis. Same-station, same-day duplicates are ranked by quality and then combined by median. From 50,909 chloride records, this leaves 50,425 visits. Eligibility requires at least 24 valid readings during the original training period, giving 438 eligible stations and 416 in testing. Every input row has an audit decision. Below-limit readings are never silently treated as zero; substitution is a separate sensitivity analysis.

## Slide 4 — Temporal evaluation (1:50–2:40)

The experiment module uses 2010 through 2020 for training, 2021 and 2022 for validation, and 2023 through 2025 for testing. Settings are selected using validation MAE, then frozen before final fitting through 2022. All four methods predict the same 10,630 test visits. Features contain only earlier observations at that station. An earlier test measurement can become history for a later forecast, but the models stay fixed. The main analysis assumes earlier laboratory results are available. A thirty-day-delay sensitivity examines that assumption. Tests alter future targets and verify that earlier features remain unchanged.

## Slide 5 — Features and models (2:40–3:35)

The ten predictors are three prior readings, their mean and sample standard deviation, elapsed days, two coordinates, and two cyclic month terms. Sample standard deviation uses a denominator of two for three readings. The first baseline repeats the last reading. The second uses the station's fitting-period seasonal median, with an overall station-median fallback. Ridge is a regularized linear model; histogram gradient boosting captures nonlinear interactions. Both ML models are pooled across stations. The model-building code fits imputation, and Ridge scaling, only on training data. Both original models optimize squared-error objectives, although settings are selected using validation MAE. That distinction motivates the later loss comparison.

## Slide 6 — The median has the lowest test MAE (3:35–4:20)

The evaluation code computes absolute errors on identical test rows. The station-season median achieves 22.50 milligrams per litre, versus 24.58 for boosting, 26.53 for the last reading, and 31.97 for Ridge. Boosting's MAE is 9.22 percent higher than the strongest comparator, so the proposed improvement hypothesis is not supported. A negative result is still useful: it shows that recent seasonal history provides a demanding benchmark, and that extra model complexity does not automatically improve the chosen objective.

## Slide 7 — Uncertainty and the choice of metric (4:20–5:05)

The bootstrap code resamples whole stations, preserving the pairing of model errors and the repeated visits within each station. With 2,000 replicates, the interval for median error minus boosting error is minus 3.63 to minus 0.57 milligrams per litre. That favors the median for MAE. Equal-station MAE also favors it. However, boosting has lower root mean squared error: 98.05 versus 104.90. Large errors and typical absolute errors therefore support different priorities. The bootstrap does not account for all spatial dependence or model-selection uncertainty, so this is a conditional comparison rather than a universal guarantee.

## Slide 8 — More detections, more false alarms (5:05–5:50)

The secondary evaluation thresholds regression predictions above 120 milligrams per litre, the Canadian long-term freshwater guideline. One exceedance does not establish prolonged exposure. Boosting detects 1,174 of the 1,434 test exceedances; the median detects 976. Boosting raises 313 false alarms, compared with 146. That means 198 additional detections at the cost of 167 additional false alarms. The plotted recall and precision make the tradeoff visible. A sampling decision needs explicit costs for missed high concentrations and unnecessary follow-up visits.

## Slide 9 — Earlier-year comparisons are exploratory (5:50–6:45)

The backtest module expands the fitting window and forecasts each year from 2016 through 2020, deriving station eligibility separately within each fold. It compares the original methods with absolute-error boosting and fixed feature ablations. The median beats both boosting losses in every fold. These are exploratory stability checks: settings selected on later validation years are reused, so the earlier years are not independent confirmation. A dedicated classifier was also evaluated on the same earlier-year visits. Compared with thresholded squared-error regression, it produces 114 fewer false alarms but 11 fewer detections. The appendix illustrates that tradeoff; it does not replace the primary result.

## Slide 10 — Availability and censoring sensitivity (6:45–7:30)

The sensitivity code delays both available history and fitting labels by thirty days. Boosting MAE rises to 26.83, showing that result availability matters. A separate half-limit analysis substitutes hypothetical values for censored or trace readings. It evaluates both the expanded cohort and the shared uncensored visits, so a cohort change is not confused with a model change. The median remains the strongest MAE comparator. These substitutions do not recover unknown concentrations, and neither sensitivity is used to retune the primary model.

## Slide 11 — Code: find only available history (7:30–8:20)

This is the feature builder's actual indexing logic. Dates are sorted within a station. The cutoff subtracts the availability delay. At zero delay, searchsorted uses the left boundary, so today's measurements are excluded. With a positive delay, the right boundary allows a result exactly old enough to be available. Subtracting one selects the latest eligible reading; requiring an index of at least two ensures three readings exist. The reproduction command runs download, cleaning, frozen evaluation, result verification, report generation, and tests. A fresh public-download clone reproduced the saved predictions exactly; that verifies computation, not every scientific assumption.

## Slide 12 — Conclusion and next research steps (8:20–9:00)

For average absolute error in this cohort, use the historical seasonal median as the benchmark. For high-concentration detection, compare explicit costs and thresholds. Physical drivers remain absent from the fitted models. The official-source audit found nearby gauges, but proximity does not prove river connectivity. The weather pilot also had many missing precipitation days. Next steps are validated river matching, complete antecedent weather data, and prospective availability checks. The main machine-learning lesson is to compare strong baselines and select metrics that reflect the real monitoring decision.

## Slide 13 — AI reflection and actual contributions (9:00–10:00)

[GROUP-AUTHORED SECTION — replace before recording. Name every AI tool used and explain its role in code, experimental design, debugging, analysis, report, slides and narration. Reflect on effectiveness and limitations using actual examples you reviewed. State each member's truthful contribution. Only claim reproduction, code review, corrections or checks after performing them. Confirm that all members are visible and audible. Rehearse this final section so the entire video is ten minutes.]
