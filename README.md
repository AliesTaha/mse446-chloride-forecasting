# Forecasting chloride in Ontario streams

MSE 446 · Group 7 · Ali Taha, Harini Karthik, Arfan Rahman

**[Read the executed notebook](chloride_forecasting.ipynb)** — all experiment code, explanations, checks, tables and figures are in this one file. No project package or separate scripts are needed.

To rerun: use Python 3.12, install the versions listed in the notebook's setup section, open it in Jupyter, and choose **Run All**. The first run downloads about 182 MB of official Ontario data; later runs verify and reuse those raw files. Models are fitted again. Generated `data/` and `results/` folders are not part of the submission.

The station-season median achieved test MAE **22.50 mg/L**, versus **24.58** for boosting on **10,630 visits at 416 stations**. The proposed 5% improvement was not supported. The notebook also reproduces availability/censoring sensitivity and the narrated earlier-year and classifier comparisons.

OpenAI Codex assisted with code, experiments, debugging and writing; the presentation includes the disclosure and reflection. Official public downloads do not by themselves resolve the course's dataset-eligibility policy.
