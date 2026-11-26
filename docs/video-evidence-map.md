# Evidence to show in the ten-minute recording

The course asks each presented experiment to have a purpose, code explanation, illustration and insight. Use this map when rehearsing the main slides. It is a review aid, not evidence that anyone has recorded or understood the presentation yet.

| Main slide | Purpose and code to explain | Illustration | Supported insight |
|---|---|---|---|
| 6 | Test the original >=5% MAE hypothesis; `experiment.py` fits the frozen models and `summarize` scores identical visits | Four-model MAE chart | Seasonal median wins this MAE comparison; the hypothesis is unsupported |
| 7 | Examine uncertainty and the metric tradeoff; `cluster_interval` resamples paired station errors | MAE, RMSE, equal-station MAE and confidence-interval values | The median's MAE advantage coexists with boosting's lower RMSE; spatial/model-selection uncertainty remains |
| 8 | Assess high-concentration decisions; `summarize` thresholds concentrations strictly above 120 mg/L and counts TP/FP/FN | Same-cohort precision/recall chart | More detections come with more false alarms; a single reading is not chronic exposure |
| 9 | Check earlier-year stability and the training-loss choice; `backtest.py` builds expanding temporal folds and refits fixed variants | Earlier-year pooled MAE chart | Median beats both boosting losses in each fold; later-selected settings make this exploratory |
| 10 | Address the TA's direct-classification suggestion; `run_fold` creates binary labels, fits a classifier and applies a fixed 0.5 probability threshold | Missed-event and false-alarm counts for the same earlier-year visits | Compared with regression, the classifier avoids 114 false alarms but misses 11 more events; no universally best decision rule is established |
| 11 | Examine release-delay and censoring assumptions; feature construction delays history and evaluation delays fitting labels; the censoring scenario changes fitting/history values | Two-model MAE chart on the same 10,630 uncensored test visits | Delay worsens boosting MAE; half-limit substitution does not overturn the baseline advantage or recover unknown truth |
| 12 | Demonstrate the core history-availability logic and reproducibility | Exact `build_features` code excerpt and reproduction command | Cutoff indexing excludes unavailable measurements; successful replay verifies computation, not all assumptions |

Slides 3–5 establish provenance, cleaning, temporal splits, shared features and model definitions before these results. Slide 13 concludes and identifies future work. Slide 14 must contain the group's truthful contributions and AI reflection.

Appendices support discussion; do not quietly add their full narration to the ten-minute plan. If presenting an appendix result, replace other material and explain its purpose, code and limitations. The physical-source appendix is an inventory feasibility audit; it points to the separate fitted weather pilot in report Appendix E. The pilot is not part of the timed main narration.

Before recording, check these distinctions aloud: pooled models versus a station-specific baseline; validation-selected settings versus inspected test outcomes; concentration thresholds versus classifier probabilities; common measured targets versus substituted labels; and planned runtime versus actual recorded duration.

The supplementary geographic-block audit in the report evaluates all eight prespecified cell partitions; one interval includes zero. Slide 7 retains the original station-bootstrap result and its spatial caveat. Do not describe that interval as robust to every geographic grouping. This supplementary analysis is not currently a separate slide or timed narration segment.


Optional slide 18 now gives the weather pilot its own editable MAE chart. Its purpose is to test two weather proxies; explain `add_weather_windows` and `weather_experiment.run_fold`, including the dates d-8 through d-2 and identical complete-case rows. The illustration compares all three methods on 179 visits at four sites. The insight is no consistent improvement in this sparse subset, not that physical drivers are irrelevant. The source notes cover all four required elements. To use it in the video, replace other content and rehearse the resulting duration; it is not an unbudgeted addition to the main script.
