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
