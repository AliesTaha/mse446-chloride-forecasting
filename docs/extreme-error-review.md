# Tracing the largest errors to source data

This is a descriptive audit performed after test inspection. It checks whether extreme errors arise from identifiable processing mistakes; it does not establish laboratory accuracy or justify excluding difficult cases.

The independent reader in `scripts/audit_prediction_sources.py` uses Python's CSV parser and the written primary quality rules. It does not call the experiment's schema adapter or cleaning functions. It verifies the pinned source checksums and reconciles all **10,630 primary held-out targets** with the two modern CSV files. It then traces the twelve largest absolute boosting errors, including each source row, units, method, qualifier, three strictly prior readings, their mean/sample standard deviation and elapsed days.

All targets reconciled. All six history-derived features matched in the twelve traced cases. Their target records use mg/L, method E3016 and blank qualifier fields; each target has one selected source record. These are properties of the source records, not proof that each laboratory measurement is error-free. CSV record numbers exclude the header and refer to logical records, not physical lines.

## Examples

| Station and visit | Measured mg/L | Boosting mg/L | Three earlier concentrations, newest first | What the trace establishes |
|---|---:|---:|---|---|
| 06008000602, 2023-01-30 | 4,480 | 1,435.79 | 1,660; 420; 188 | The underpredicted peak appears as 4,480 mg/L in the source, with the expected historical inputs |
| 06008200302, 2023-01-30 | 7,160 | 4,260.30 | 2,940; 1,620; 587 | The largest observed concentration among these examples is not a unit conversion introduced by the pipeline |
| 06008200302, 2024-02-28 | 393 | 2,124.53 | 4,910; 820; 154 | A sharp fall after a high reading is also difficult; large errors are not limited to missed peaks |
| 06003800102, 2023-02-13 | 70 | 1,524.38 | 490; 488; 1,300 | Correct historical features do not guarantee a good pooled-model forecast |

The twelve selected visits account for **8.22% of boosting's total absolute error and 41.09% of its total squared error**. This is a descriptive concentration of loss, not a new significance test. It illustrates why RMSE is sensitive to a small number of difficult visits. The audit does not attribute a physical cause to those events or claim that the pattern explains every between-model difference.

No rows were removed, no quality flags were changed, and no model settings were selected from these examples. The original evaluation remains intact. Investigating potential laboratory or monitoring errors would require additional evidence from the data provider.

## Reproduce

After the primary pipeline, run:

```sh
uv run python scripts/audit_prediction_sources.py
```

The command is also included at the end of `bash scripts/reproduce_exploratory.sh`. Detailed evidence is written to `results/exploratory/prediction-source-audit.json`. It binds the raw source files, feature matrix, saved predictions and executed audit code by SHA-256. It makes no network requests and does not refit any estimator.

## Full primary-history reconciliation

A complementary audit in `scripts/audit_all_history.py` extends independent reconstruction to both legacy files and both modern files. It reads the raw CSVs with the standard-library parser, applies the documented primary quality and duplicate rules, and independently obtains **50,425 visits from 50,909 chloride records, excluding 338 records**. All visit keys and targets match the production adapter/cleaner output.

It then checks all **48,168 primary feature rows**, spanning training, validation and testing, against histories reconstructed using calendar dates and binary search. The target, three lags, mean, sample standard deviation, elapsed days and latest history date all match. The feature matrix must also match the original frozen checksum. This expands the earlier twelve-case feature check without removing or modifying any observations.

Run `uv run python scripts/audit_all_history.py` after primary data preparation, or use the exploratory reproduction command, which now includes both audits. `docs/receipts/all-history-audit.json` records the completed clean-revision run; new executions write `results/exploratory/all-history-audit.json`.

The independent reconstruction does not reuse the production parser or cleaner; those functions are invoked separately to obtain the comparison cohort. Agreement between two implementations is evidence about transformation consistency, not a guarantee that the written rules are scientifically optimal. The expanded audit independently reads station-coordinate pairs with the standard-library CSV parser and checks latitude, longitude, year and sine/cosine month encodings for all 48,168 feature rows. Conflicting raw coordinate pairs remain missing under the documented rule. Calendar formulas use an absolute tolerance of 1e-12 for platform math rounding; the frozen feature checksum separately enforces the original exact values. Together with the history check, this covers all ten predictors. Delayed availability and censoring sensitivities are not independently reconstructed, and the audit cannot establish source measurement accuracy, historical station-location accuracy or release timing.
