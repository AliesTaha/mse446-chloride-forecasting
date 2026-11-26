# Proposal-to-implementation review

Read-only cross-check of the live **Group7_Chloride_Proposal** on November 26, 2026:
https://docs.google.com/document/d/11y2-_-RJNgMRRY3cr_Y7CXJnOkhd2Kf5R3coeNd3M74

The proposal was not edited during this review. Its current text contains no occurrence of “Kaggle.” It explicitly says that official-source downloading does not establish dataset eligibility and that instructor confirmation will be sought. Those are separate claims; absence of the word does not imply approval.

## Original commitments

| Proposal commitment | Implementation and evidence |
|---|---|
| Next monitored visit at established Ontario stations; concentration in mg/L | One station/date target; no claim about unseen stations or continuously observed peaks |
| 2010–2025 PWQMN, coordinates and quality dictionaries | Seven official-source resources pinned by checksum in the source manifest |
| At least 24 valid training observations and three earlier visits | Eligibility uses 2010–2020 only; past-only feature construction is tested |
| Three lags, mean, variability, elapsed time, location and planned month/season | Ten shared ML inputs; variability means sample standard deviation; calendar information uses cyclic month sine/cosine. Season is used for the baseline and reporting, not an additional independent ML column |
| Exclusions and retained observations by station and year | Data audit and detailed ledgers are generated; censoring is excluded in the primary analysis and tested with half-limit substitution |
| Persistence, station-season median, Ridge and histogram boosting | All four predict identical visits within each evaluation scenario |
| Training-only imputation and Ridge scaling | Saved pipelines include preprocessing; restored estimators reproduce saved predictions exactly |
| Train through 2020, validate 2021–2022, refit through 2022, test 2023–2025 | Frozen configuration and chronological partitions; earlier test observations may inform later features without model refitting |
| At least 5% lower MAE plus station-bootstrap interval excluding zero | Original hypothesis retained and reported as unsupported; no replacement hypothesis selected from test outcomes |
| MAE, RMSE, equal-station MAE, seasonal errors and >120 mg/L event metrics | Saved evaluation, seasonal tables and report; a single exceedance is not described as chronic exposure |
| Validation permutation importance | Computed on validation data; interpreted as predictive association, not causation |
| Thirty-day results-availability sensitivity | Delays historical features and the final training-label cutoff; the latter was a disclosed post-evaluation correctness repair |
| Commented code, instructions, slides, video, contributions and AI reflection | Code, instructions, report, slides and script prepared; actual video, contributions and reflection remain for the group |

## Choices and extensions that must remain explicit

The primary seasonal median is fitted on feature-eligible training visits. It therefore omits initial visits without three historical observations. The proposal did not specify this detail. The code walkthrough discloses it, and an exploratory earlier-year comparison also fits the median using all available historical visits. The frozen primary result has not been silently replaced.

The primary proposal excludes weather integration, deep learning and unseen-station forecasting. The original physical-driver work is a source-coverage feasibility audit. A later, separately specified exploratory pilot fits precipitation and temperature summaries on a restricted weather-complete subset; it does not change the primary proposal or frozen result. See docs/weather-results.md. The dedicated classifier, absolute-loss boosting, feature ablations and earlier-year folds are exploratory extensions after primary test inspection. Later-selected settings in those folds prevent treating them as an independent nested confirmation.

The proposal's AI disclosure says that ChatGPT supported topic explorations. That historical sentence is insufficient to describe the code, experiments, debugging and artifact drafting performed since then. The group must supply an accurate final disclosure and reflection. No historical proposal disclosure or member contribution statement was changed here.

The proposal lists planned milestone dates, not evidence that a milestone happened on that date. Repository commits and execution receipts are the record of actual work.

## Related-work and dataset-policy check (November 26)

Published chloride prediction already uses this data family. Zhang et al. (2021) identifies PWQMN in its data availability statement; the indexed publisher methods describe a random two-thirds training split. This differs from our chronological holdout. The publisher's full page returned 403, so this review relies on its indexed excerpts and the accessible author abstract, not a claimed full-text reading. Sources: [publisher record](https://www.sciencedirect.com/science/article/abs/pii/S0269749121016985), [author abstract via PubMed](https://pubmed.ncbi.nlm.nih.gov/34537597/).

Elsayed et al. (2025) studied a separate nine-site Lower Whitemans Creek sampling campaign, with flow, precipitation and field covariates. Its full methods describe a 70/30 division; that statement alone does not establish a chronological split. This is related environmental context, not evidence that the exact PWQMN cohort was reused. [Full article](https://www.frontiersin.org/journals/environmental-science/articles/10.3389/fenvs.2025.1543852/full).

The defensible contribution of this project is the explicit forecasting information set, historical baselines, chronological evaluation and reproducibility. It does not establish a first-ever application or better performance than those papers: datasets, covariates, sampling and evaluation differ. No paper code or fitted model was copied into this project during the review, and the frozen experiment was not redesigned to follow these findings.

Prior publication is a concrete reason to preserve the dataset-policy caveat. It does not by itself prove that the course prohibits the project, and this search is not an exhaustive novelty review or proof of absence from Kaggle. Any actual instructor clarification remains group-provided evidence; no message was sent.


## Response to the visible proposal feedback

The overall LEARN feedback was reread on November 26, 2026 from the [Project Proposal feedback page](https://learn.uwaterloo.ca/d2l/lms/dropbox/user/folder_user_view_feedback.d2l?db=418238&grpid=1320731&isprv=0&bp=0&ou=1292940). It still shows 5/5. The submitted PDF link remains blocked by the browser, so this table covers the visible overall comments only; it does not establish whether additional inline annotations exist.

| Feedback topic | Response implemented | Evidence and remaining limit |
| --- | --- | --- |
| Specify variability | Use the sample standard deviation of the three available chloride lags (`ddof=1`). | `build_features` in `src/chloride/data.py`; hand calculation and real-visit example in the walkthrough. Variability is over three irregular visits, not a fixed daily interval. |
| Specify features and datasets | Define all ten shared predictors, their units and availability rules, and pin the seven official PWQMN resources. | `FEATURES`, `docs/data-dictionary.md` and `docs/receipts/source-manifest.json`. The primary study uses chloride history, location and calendar information. |
| Consider physically relevant covariates | Audit flow/climate source coverage, then run a separately specified precipitation/temperature pilot with identical complete-case rows for both model variants. | `weather_data.py`, `weather_experiment.py`, `docs/weather-results.md` and report Appendix E. Pooled weather MAE is 198.24 versus 198.08 mg/L without weather on this 179-visit subset; this provides no consistent gain. Severe completeness and proximity limitations prevent generalizing it to the original population. |
| Consider contaminant-transport physics | Identify the required upstream/downstream connectivity and flow alignment as unresolved. No transport equation or physics-informed model has been implemented. | `docs/physical-driver-feasibility.md`. Nearby gauges are an inventory screen, not validated hydrological matches. This suggestion remains future work; the weather pilot does not fulfill it. |
| Compare a direct exceedance classifier | Fit a dedicated classifier with a fixed 0.5 threshold on the same earlier-year visits used for the regression comparison. | `run_fold` and `compare_event_decisions` in `backtest.py`; main slide 10. The classifier has 339 false alarms and 395 missed exceedances, versus 453 and 384 for thresholded squared-error regression. These are exploratory results, not a new primary holdout claim. |
| Clarify pooled versus per-station models | Ridge, boosting and the dedicated classifier pool locations; the median baseline uses station-specific history. | `predictions` and `median_predict` in `experiment.py`. Coordinates and past concentrations represent some site differences, but the primary study does not fit a separate ML estimator for every station. A later [supplementary comparison](station-model-results.md) fits local Ridge on matched earlier-year cohorts: MAE improves relative to pooled Ridge, but the seasonal median remains lower overall. Neither comparison resolves transport differences. |

For the video, state the implemented changes and the remaining physics limitation plainly. Presenting the weather pilot would require adjusting the ten-minute selection and explaining its purpose, code, illustration and limits; its full experiment is currently supplementary. The main deck already covers the direct-classifier comparison. Neither implementing feedback nor receiving full proposal credit guarantees a final grade or supplies separate dataset-policy approval.
