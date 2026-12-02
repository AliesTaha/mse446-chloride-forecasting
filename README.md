# Forecasting chloride in Ontario streams

A reproducible MSE 446 Group 7 project using official Ontario PWQMN records from 2010–2025. The study forecasts the concentration at a planned visit to an established station from past measurements, location, and season.

For the prepared slides, report and recording checklist, see [Start here](docs/start-here.md). The default GitHub branch and current reviewed development branch is `quality-audit`; `main` retains the earlier first draft. Ordinary clones now select `quality-audit` automatically.

## Main result

On 10,630 held-out visits at 416 stations (2023–2025), the station-season median achieved **22.50 mg/L MAE**, compared with **24.58 mg/L** for histogram gradient boosting. The proposed 5% improvement hypothesis was **not supported**. Boosting had lower RMSE and higher recall above 120 mg/L, with more false alarms. A later geographic-block sensitivity found that one of eight intervals included zero: the observed error ranking is unchanged, but uncertainty depends on the spatial grouping. See the generated technical report and `docs/experiment-plan.md` for all partitions and limitations.

## Reproduce

**From the submitted ZIP:** extract the archive, open a terminal in the extracted `mse446-chloride-forecasting` folder, install [uv](https://docs.astral.sh/uv/), and run:

```bash
bash scripts/reproduce_all.sh
```

This path does not need GitHub access. For a quick code check before downloading data:

```bash
uv sync --frozen --all-groups --python 3.12
uv run pytest -q
uv run ruff check src tests scripts
```

**From GitHub instead:** with private-repository access, run:

```bash
git clone --branch quality-audit https://github.com/AliesTaha/mse446-chloride-forecasting.git
cd mse446-chloride-forecasting
bash scripts/reproduce_all.sh
```

The repository is private; cloning requires access. A prepared review ZIP can instead be extracted and run with the same command from its project folder; it does not require a `.git` directory. The complete runner installs pinned Python 3.12 dependencies, downloads approximately 190 MB of official PWQMN data, verifies checksums, builds features and evaluates the **committed frozen settings**. It then runs exploratory comparisons and audits, earlier-only selection, pooled/local Ridge comparison, pinned physical-source and weather replays, slide-content verification and the delivered-report integrity check. Report generation and tests are included. It does not retune on test data. Allow several minutes; actual duration depends on network and CPU.

If Ontario revises a source file, checksum verification stops the run. Obtain the original snapshot or explicitly version a new study; do not silently bypass the check and call it an exact reproduction. No bulk PWQMN modeling data are committed. Four compact, compressed public API responses are included for the physical-source feasibility audit, plus seven pinned daily climate series for the separate weather pilot. No credentials are needed for public Ontario downloads. Downloads use separate temporary files, validate both checksum and size before publishing, and preserve any cache file created concurrently. Run the full experiment pipeline only once per working directory: its generated result paths are shared. The complete runner writes `results/reproduction-status.txt` with its start time, last stage, completed-stage count and exit status. A stale `running` entry after a machine shutdown or forced kill is not proof that a process is still alive; `succeeded` describes that invocation, not subsequent edits to its artifacts. Scientific verifiers remain authoritative for artifact consistency.

### Complete technical replay

For the original primary study alone, run `bash scripts/reproduce.sh`. Run `bash scripts/reproduce_all.sh` to execute the primary study, all exploratory analyses and source/coverage audits, earlier-only model selection, pooled/local Ridge comparison, physical snapshot replay, the weather pilot, packaged slide-content verification and the delivered-report integrity check. It stops on the first failed stage. This is also the full-data CI entry point. It does not rebuild the PowerPoint or verify the group-owned video, contributions or disclosure. Individual stage commands remain available below.

### Primary study, step by step

```bash
uv sync --frozen --all-groups --python 3.12
uv run python -m chloride.download
uv run python -m chloride.data
# Use the original selected configuration:
cp docs/receipts/frozen-config.json results/frozen-config.json
uv run python -m chloride.experiment evaluate
uv run python -m chloride.verify
uv run python scripts/audit_saved_models.py
uv run --all-groups python -m chloride.report
uv run --all-groups pytest -q
uv run ruff check src tests scripts
```

The original validation-selection command is `uv run python -m chloride.experiment select`. It is optional historical reconstruction, not a required step for frozen reproduction; it writes `results/frozen-config.json`. The commands above deliberately use the committed configuration.

## Repository layout

- `src/chloride/download.py`: source retrieval, atomic downloads, checksums.
- `src/chloride/data.py`: schema normalization, quality rules, duplicate resolution, past-only features.
- `src/chloride/experiment.py`: validation search, frozen refit/evaluation, paired station bootstrap, threshold metrics.
- `src/chloride/report.py`: reproducible figures and PDF technical report.
- `tests/`: leakage, availability, eligibility, duplicate-quality, baseline, and metric checks.
- `docs/experiment-plan.md`: design and disclosed correctness correction.
- `docs/receipts/`: input hashes, frozen validation settings, audit, final aggregate results.
- `docs/video-script.md`: timed draft for the team's recording.
- `docs/team-review.md`: remaining human review and submission requirements.
- `data/`, `results/`: ignored raw data and generated outputs.

## Outputs

`results/technical-report.pdf`, `results/evaluation.json`, test predictions for three scenarios, fitted ML models, validation trials/importance, year/station coverage, and figures. Joblib files are local artifacts; load only trusted model files. The current editable presentation is `deliverables/chloride-slides-draft.pptx` (see `docs/presentation.md`). The older cloud deck is not synchronized. Generated report and slides are drafts for team review.

For field meanings, units, join keys and record-level audit decisions, see the [data dictionary](docs/data-dictionary.md).

## Design

Original training years: 2010–2020. Validation: 2021–2022. Refit through 2022; test: 2023–2025. Eligibility is fixed from training history (24 valid observations). Predictors use three strictly earlier observations. The final models are not updated during test years; earlier test measurements may supply later predictors. The 30-day sensitivity also delays training-label availability at refit.

Both ML models optimize squared-error loss while parameter selection uses validation MAE. No test-driven tuning was performed. Thresholded regression is not a separate classifier. This is a retrospective study, not a deployed environmental warning system.

## Attribution and academic provenance

Contains information licensed under the Open Government Licence – Ontario. Source: [Ontario PWQMN](https://data.ontario.ca/dataset/provincial-stream-water-quality-monitoring-network). Guideline context: [CCME chloride](https://ccme.ca/en/chemical/28).

Weather and hydrometric response snapshots are sourced from Environment and Climate Change Canada under its [Data Services End-use Licence](https://eccc-msc.github.io/open-data/licence/readme_en/). See the [snapshot attribution and contents](docs/source-snapshots/README.md) for their scope and provenance.


## Exploratory extensions

The `quality-audit` branch adds explicitly exploratory analyses after the original test results were seen. See `docs/exploratory-protocol.md` for their interpretation and limits.

```bash
bash scripts/reproduce_exploratory.sh
```

Run the primary reproduction first. This command verifies the source cache and primary artifacts, refits the exploratory models, regenerates diagnostics, and compares the results with committed references. It writes to `results/exploratory/`, preserving the original evaluation. The exploratory verifier checks prediction/curve hashes, recalculates every fold and pooled metric from CSV, rebuilds the precision–recall curve, and compares both scientific summaries with their references. This is a reproduction check, not new confirmation of an already-inspected result. Earlier-year folds independently determine station eligibility from their own fitting history. The fixed estimator settings were selected on later validation years, so this is a descriptive stability check, not a fully nested historical selection experiment. Station traces are selected by training-period coverage, not attractive test outcomes.

The exploratory command also independently reconciles all primary held-out targets with the raw modern source CSVs and traces the prior observations behind the twelve largest boosting errors. It additionally reconstructs all 50,425 primary visits and checks all ten predictors of all 48,168 primary feature rows, with independently read catalogue coordinates and calendar formulas, including training and validation. See `docs/extreme-error-review.md`; no observations are removed or models retuned by these audits.

The full exploratory command has also passed on a fresh Linux runner and a clean local checkout. `docs/receipts/exploratory-reproduction.json` records the runs, hashes and small cross-platform numeric differences; no reference tolerance was relaxed.

### Report evidence and extension scope

The generated eleven-page report includes the original frozen comparison plus six explicitly exploratory appendices: earlier-year model/loss/feature comparisons, same-cohort classification and station diagnostics, physical-driver source feasibility, historical selection/source verification, the weather-feature pilot with its coverage limits, and the matched pooled/local Ridge comparison. Primary tables and event counts are derived from current result files; extension numbers and figures use the committed aggregate receipts. `results/report-sources.json` records the SHA-256 of all 17 numeric inputs, the generated PDF, prose and eight figure files, and the report builder with its source revision. The reviewed export is bound to `docs/receipts/report-build.json`. `uv run python scripts/verify_report.py` rejects a delivered PDF, builder or committed extension input that differs from that receipt; CI, the full replay and review packaging also check this binding. This integrity check does not establish scientific validity or visual quality, and it does not compare the six generated primary inputs byte-for-byte across reruns. It checks all 11 committed extension inputs; scientific reproduction separately verifies the regenerated primary results. Building the report does not rerun the extensions.

The report smoke test renders a temporary PDF from fixtures and changes selected metrics to check that the narrative updates, rather than retaining hardcoded event counts. Install the report dependency group when running the full test suite (`uv sync --frozen --all-groups --python 3.12`).

### What verification proves

`python -m chloride.verify` now checks 15 run-artifact hashes, rejects missing/invalid dates or dates outside the declared 2023–2025 holdout (and inconsistent year fields), recomputes scientific summaries from the three saved prediction CSVs (including both common-cohort views), and compares all original scientific fields within declared tolerances. Evaluation records code hashes and Git worktree status as well as environment/model settings. Changed or missing artifacts fail verification. Integer reference values (such as counts and integer settings) must match exactly; finite floating-point metrics use the declared tolerances. The optional `--summary-only` flag deliberately skips these integrity checks and must not be presented as full reproduction. Hashes protect against accidental stale or mixed outputs; they are not digital signatures or proof of scientific validity.

The primary pipeline has also passed a fresh public-download reproduction on a GitHub-hosted Linux x86_64 runner, with the original feature checksum and all scientific comparisons unchanged. See `docs/receipts/linux-reproduction.json`. Calendar sine/cosine values use the twelve original frozen values to avoid platform-specific final-bit math differences; this preserves the original experiment instead of weakening its checksum gate.

### Source archive and revision tracking

`scripts/package_review.py --output results/review/project-review.zip` exports a clean committed revision, excluding local data, generated results, environments and Git internals. Run it with `uv run python`. The ZIP includes the reviewed slides/report, source, tests, pinned dependencies, instructions and compact physical-audit response snapshots. It remains a draft until the group's own disclosure, contributions and video are completed.

Git expands `SOURCE_REVISION` during archive creation. An extracted run records that revision with `revision_source: archive-marker` and `git_worktree_status: null`; it does not claim an unmodified Git checkout. Source-file hashes describe the actual code executed. Plain copies without a valid marker report an unavailable revision rather than failing or borrowing an unrelated parent repository's commit. The package command stages and validates the ZIP before publishing it, refuses existing ZIP or receipt paths, and rolls back its new ZIP if receipt publication fails. Packaging requires Git; the packaging and Git-repository fixture tests skip when Git is unavailable so scientific archive reproduction does not gain that requirement. Tests of unavailable revision information and archive-marker fallback still run. Successful packaging alone is not evidence that the extracted code runs.

### Earlier-only historical parameter selection

After the primary and exploratory commands, run `bash scripts/reproduce_historical_selection.sh`. This separately selects settings using only the year before each 2016–2020 forecast, then refits on all earlier eligible history. It preserves the original study and requires identical outer cohorts to the fixed-setting comparison. The 70 candidate fits and 13,814 forecasts reproduced on fresh Linux with unchanged numeric tolerances. See [results and interpretation](docs/historical-selection-results.md) and `docs/receipts/historical-selection-reproduction.json`.

### Exploratory weather pilot

Run `bash scripts/reproduce_weather.sh` after primary feature preparation, or use the complete runner. It replays seven pinned ECCC daily series, reconstructs the training-coverage-selected pilot and complete prior-day windows, refits five annual comparisons and verifies saved cohorts, coverage, predictions and metrics. No new weather download is required.

Only 359 of 1,846 matched rows had complete weather windows; the forecast comparison covers 179 visits at four sites. Adding precipitation and temperature summaries gave pooled MAE 198.24 versus 198.08 mg/L for the same boosting model without weather, while the seasonal median achieved 136.85. These subset scores are not comparable to the full-cohort scores as a feature-only contrast. See [protocol](docs/weather-extension-protocol.md), [results and limitations](docs/weather-results.md) and report Appendix E.

### Saved estimator round trip

Primary reproduction also runs `uv run python scripts/audit_saved_models.py` immediately after generating and verifying its local model files. It reloads all six Ridge/boosting pipelines, checks feature names and order, aligns every held-out row, applies the documented zero clipping and compares the predictions with the saved CSVs. The clean local audit reproduced all 63,948 model/scenario prediction values exactly. The result is recorded in `results/saved-model-replay.json`.

This command is for trusted models generated by this workflow; joblib deserialization can execute code. The ordinary `python -m chloride.verify` command continues to verify hashes and scientific summaries without loading estimators. Successful reloading checks serialization consistency, not a new independent training experiment or deployment readiness.


### Exploratory station-specific models

`bash scripts/reproduce_station_models.sh` compares pooled and station-specific Ridge with the same eight history/calendar features and matched earlier-year visits. On 13,658 visits, local Ridge lowers MAE from 36.86 to 26.51 mg/L, while the seasonal median remains better at 23.41. Local Ridge's RMSE is slightly worse than pooled Ridge's. The fixed later-selected alpha, different local/global scaling and penalty per observation, and extra fitting-history gate limit interpretation. See [protocol](docs/station-model-protocol.md) and [results](docs/station-model-results.md). The complete runner includes this supplement.
