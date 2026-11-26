# Ten-minute video script — draft for group rehearsal

Target: about 9 minutes of technical narration plus up to 1 minute for the group's completed AI reflection/contribution summary and transitions. Rehearse with the actual slides; pace and pauses determine the final duration. All members must appear visibly and speak. Assign speakers yourselves; a speaking part is not evidence of a project contribution.

## Slide 1 — Forecasting chloride in Ontario streams (0:00–0:30)

Our project asks whether a stream's recent measurements can predict its chloride concentration at the next monitoring visit. We use Ontario's Provincial Water Quality Monitoring Network and compare two historical baselines with two machine-learning methods. The main result is that a simple station-and-season median gave the lowest average absolute error. Boosting offered a different tradeoff: it reduced large squared errors and detected more high concentrations, but also produced more false alarms.

## Slide 2 — Question and hypothesis (0:30–1:10)

The target is chloride concentration in milligrams per litre at an established station, conditional on the date of its next visit. We are not predicting where monitoring stations should be placed or forecasting completely new stations. Our proposal required boosting to reduce mean absolute error by at least five percent compared with the strongest baseline or Ridge model. We also required a confidence interval excluding zero. Forecasts could help prioritize sampling, but a prediction does not establish ecological damage or identify the source of pollution.

## Slide 3 — Data and audit (1:10–2:00)

We downloaded the official provincial files for 2010 through 2025 and recorded their checksums. The source changes format in March 2021, so the ingestion code has two schema adapters. Across both formats we identified 50,909 chloride records. We excluded unreliable, approximate, unknown-quality, and below-limit records in the primary analysis, then resolved duplicate station-date observations. This left 50,425 visits. Stations needed at least 24 valid readings during the original training period. That produced 438 eligible stations, with 416 represented in the final test set. Below-limit readings were not treated as zero; we examined substitution separately.

## Slide 4 — Preventing future information from leaking in (2:00–2:55)

We trained on 2010 through 2020, selected settings on 2021 and 2022, and then froze those choices. After refitting through 2022, we evaluated 2023 through 2025. All four methods predict the same 10,630 test visits. For each visit, the feature builder searches the station's sorted history for strictly earlier dates. Same-day records cannot become predictors. Earlier test measurements can inform later forecasts, because those measurements would then be historical, but the fitted models are not retrained during the test period. Our tests change future target values and confirm that earlier features do not change.

## Slide 5 — Features and models (2:55–3:50)

The models use the previous three chloride readings, their mean and sample standard deviation, days since the latest measurement, coordinates, and cyclic month encodings. The standard deviation uses a denominator of two for the three observations. We fit one pooled model across stations. Our first baseline repeats the last reading. The second takes the station's training-period seasonal median, falling back to its overall median. Ridge adds a regularized linear model, while histogram gradient boosting captures nonlinear interactions. Imputation and scaling are fit only on training data. A small validation search selects settings; neither model is tuned using test performance. Both ML models train with squared-error objectives, even though model selection uses absolute error.

## Slide 6 — Main result (3:50–4:35)

The station-season median achieved a test mean absolute error of 22.50 milligrams per litre. Boosting achieved 24.58, persistence 26.53, and Ridge 31.97. Boosting's absolute error was therefore 9.22 percent higher than the strongest comparator, rather than the required five percent lower. Our main hypothesis is not supported. This is still an informative result: the historical seasonal pattern is a strong benchmark, and extra model complexity does not automatically improve the metric we chose.

## Slide 7 — Uncertainty and alternative metrics (4:35–5:25)

We estimated uncertainty by resampling whole stations, preserving the pairing of predictions and the dependence between visits at a station. Across 2,000 bootstrap replicates, the interval for median error minus boosting error ran from minus 3.63 to minus 0.57 milligrams per litre. That favors the median for absolute error. Equal weighting of station-level errors also favors the median. However, boosting's root mean squared error was 98.05, compared with 104.90 for the median. This suggests a different balance of typical and large errors. The intervals do not account for all spatial dependence between nearby stations, so they should not be interpreted as universal guarantees.

## Slide 8 — Detecting readings above 120 mg/L (5:25–6:15)

We also thresholded predictions above the Canadian long-term freshwater guideline of 120 milligrams per litre. A single reading above this level does not prove prolonged exposure. There were 1,434 such readings in our test data. Boosting detected 1,174, compared with 976 for the median. That increases recall from 68.1 to 81.9 percent. The cost is more false alarms: 313 rather than 146. Boosting therefore found 198 additional high readings while generating 167 additional false alarms. Whether this is useful depends on the relative cost of extra sampling and missed high concentrations. We did not train a separate classifier.

## Slide 9 — Where errors are largest (6:15–6:55)

Winter was the hardest observed season. Boosting's winter absolute error was 103.00, compared with 78.61 for the median. There were only 908 winter visits, versus 3,568 summer visits, so coverage is uneven. In summer, boosting slightly outperformed the median. Validation permutation importance identified the recent-history mean and last reading as the strongest predictors. Those inputs are correlated, so their rankings describe predictive associations rather than independent causal effects. Irregular sampling can also miss short-lived concentration peaks entirely.

## Slide 10 — Availability and censoring sensitivity (6:55–7:45)

The main analysis assumes earlier results were available before later visits, because the files lack laboratory-release timestamps. A sensitivity analysis waits thirty days before using a measurement and also delays the training-label cutoff. This increases boosting error, showing that availability matters. We also reran the analysis with below-limit and trace values replaced by half their stated limit, or half the reported legacy bound. We compared both the expanded cohort and the shared uncensored test visits. The median remained the strongest absolute-error comparator. These substitutions are hypothetical values, not recovered ground truth, and neither sensitivity was used to retune the primary model.

## Slide 11 — Code and reproduction (7:45–8:25)

The repository separates downloading, cleaning, modeling, and reporting. The download step records and verifies source hashes. The data step normalizes the two formats and constructs historical features. The experiment module separates validation selection from frozen evaluation, then exports predictions, metrics, and uncertainty estimates. A single reproduction script installs the pinned environment, downloads the data, runs the frozen experiment, generates the report, and executes the tests. The Git history records the design, implementation, and parameter freeze. A later correctness fix to delayed training-label availability is documented; it did not change the primary model or its result.

## Slide 12 — Conclusion and next steps (8:25–9:10)

For average absolute error in this cohort, the historical station-season median is the best tested method. Boosting is a possible alternative when missed high concentrations or large squared errors matter more, but its extra false alarms must be considered. We addressed the proposal feedback by specifying variability, clarifying that the ML models are pooled, and documenting omitted physical drivers. Rainfall, streamflow, upstream connections, and transport physics remain outside this study. A dedicated exceedance classifier and a predeclared absolute-error boosting model are sensible future experiments. The main lesson is to match the model and evaluation metric to the actual monitoring decision, and to take strong simple baselines seriously.

## Slide 13 — AI use and team contributions (9:10–10:00)

The group must replace this section and the corresponding slide with its accurate disclosure, reflection, and contribution summary. State which tools were used, what they helped produce, how you checked their work, and what each member actually completed. Do not claim independent implementation of AI-generated code. Include the concrete review or reproduction each member performed only after doing it. Finish within the ten-minute total after rehearsal.
