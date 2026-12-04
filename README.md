# Forecasting chloride in Ontario streams

MSE 446 · Group 7 · Ali Taha, Harini Karthik, Arfan Rahman

**Start with [the executed experiment notebook](notebooks/chloride_forecasting.ipynb).** It explains the question, runs the code, and displays the findings.

## Project contents

- `src/mse446_chloride/` — acquisition, cleaning/features, model fitting and evaluation code.
- `data/raw/` — the four original official measurement CSVs and coordinates, losslessly compressed.
- `data/manifests/` — original source URLs and checksums.
- `data/processed/` — selected chloride records, clean visits and feature CSVs.
- `notebooks/` — executed experiment with inline checks and plots.
- `artifacts/` — result summaries, prediction CSVs and fitted primary models.
- `reports/tables/` — CSV tables behind the report and presentation.
- `reports/figures/` — attachment-ready PNG figures.

## Run

Use Python 3.12. From the project directory:

```bash
python -m pip install -r requirements.txt
jupyter notebook notebooks/chloride_forecasting.ipynb
```

Choose **Restart Kernel and Run All**. The included raw archives are verified and unpacked locally; no data download is required. The notebook rebuilds processed data, fits models, checks published values and regenerates the saved tables and figures. Saved outputs are also readable without running anything. Models use two CPU threads and no GPU. The notebook uses no Unix-only modules. The measured execution excludes dependency installation; CPU-seconds are accumulated processor time, not a processor count.

## Finding

On 10,630 test visits at 416 stations, the station-season median achieved MAE **22.50 mg/L**, versus **24.58** for boosting. The proposed 5% improvement was not supported. Boosting had lower RMSE and more exceedance detections, with more false alarms. Earlier-year and classifier comparisons are exploratory because their fixed settings were selected on later validation years.

Official public downloads establish provenance, not course dataset-policy permission. OpenAI Codex assisted with code, experiments, debugging and writing; the presentation includes disclosure and reflection.
