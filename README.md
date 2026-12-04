# Forecasting chloride in Ontario streams

**[Open the executed notebook →](chloride_forecasting.ipynb)**

MSE 446 · Group 7 · Ali Taha, Harini Karthik, Arfan Rahman

Predict chloride at the next monitoring visit using recent measurements, location, and season. Official Ontario PWQMN data, 2010–2025.

## Result

On **10,630 test visits at 416 stations** (2023–2025):

| Model | MAE (mg/L) | RMSE (mg/L) |
|---|---:|---:|
| Last observation | 26.53 | 144.26 |
| Station-season median | **22.50** | 104.90 |
| Ridge | 31.97 | 130.59 |
| Gradient boosting | 24.58 | **98.05** |

Boosting did not achieve the proposed 5% MAE improvement. It detected more high concentrations, with more false alarms. The notebook includes the paired uncertainty interval, availability/censoring checks, earlier-year comparisons, and a direct exceedance classifier.

## Run

Install [uv](https://docs.astral.sh/uv/), then:

```bash
bash scripts/reproduce.sh
```

This installs pinned Python 3.12 dependencies, downloads about 190 MB of public data, rebuilds features, runs the experiments, and checks the results. It uses the original validation-selected settings; it does not retune on the test set. Downloads are cached and verified. Generated files go to ignored `data/` and `results/` directories. Run one pipeline at a time in a working directory.

To execute the notebook instead:

```bash
uv sync --frozen --all-groups --python 3.12
uv run --all-groups jupyter nbconvert --execute --to notebook --inplace \
  --ExecutePreprocessor.timeout=1800 chloride_forecasting.ipynb
```

## Where to look

- **`chloride_forecasting.ipynb`** — experiment walkthrough, executed tables and plots.
- **`src/chloride/`** — data preparation, forecasting, sensitivity checks and evaluation.
- **`config/`** — selected model settings and pinned official source URLs/checksums.
- **`reference/`** — three compact result summaries used to check reproduced numbers.
- **`tests/`** — focused checks for data cleaning, leakage, metrics and reproduction (`uv run pytest -q`).

## Interpretation

Train 2010–2020, select on 2021–2022, refit through 2022, test 2023–2025. Models use three latest eligible readings and remain fixed during testing. Earlier test observations may supply later predictors. These are established-station, retrospective forecasts; they do not establish new-station performance or ecological causation. Earlier-year comparisons reuse later-selected settings and are exploratory.

The notebook covers narrated slides 1–14. The preserved `quality-audit` branch contains supplementary investigations and historical work. Presentation files and historical run logs are intentionally outside the default code tree. The source data are licensed under the Open Government Licence – Ontario: [PWQMN catalogue](https://data.ontario.ca/dataset/provincial-stream-water-quality-monitoring-network).
