# Start here: reviewing and recording the project

This repository contains an AI-assisted project draft. The original hypothesis is not supported: the seasonal-median baseline has lower MAE than boosting. That negative finding is the main result, not a defect to hide by choosing a different test metric.

## Review the prepared materials

1. Open `deliverables/chloride-slides-draft.pptx`. Slides 1–14 are the main story; 15–18 are optional appendices. Slide 14 needs your own AI reflection and actual contribution summary. For quick reading without PowerPoint, `deliverables/chloride-slides-visual-preview.pdf` contains the same reviewed slide images; it has no speaker notes or editable charts.
2. Read `deliverables/technical-report-draft.pdf` for methods, uncertainty, sensitivities and exploratory analyses. The report is supplementary; it does not replace the required video.
3. Read `docs/video-script.md` alongside the slides. Its timestamps are a plan, not a measured recording. Rehearse the complete presentation, including the group-authored final minute.
4. Use `docs/code-walkthrough.md` to follow the numerical lag example and practice the technical questions. Then inspect `docs/worked-visit.md` for a real visit traced to source records and prediction errors. Be ready to explain the actual code shown on slide 12.
5. Consult `docs/data-dictionary.md` for feature units, file keys and the source-record-to-model-row counts.
6. Read `docs/experiment-map.md` to distinguish comparable cohorts and the purpose of each extension.
7. Use `docs/requirements-checklist.md` to distinguish prepared technical evidence from remaining group-owned work.

## Run it yourself

Clone the `quality-audit` branch as shown in the README, or extract the prepared review ZIP and open its project folder. Then run `bash scripts/reproduce_all.sh` for the complete technical replay. For the primary study alone, use `bash scripts/reproduce.sh`. The raw source files are public; the GitHub repository itself is private. The first run downloads about 190 MB. Check the final command exits successfully, reports passing tests and writes `results/verification.json` with `summary_only: false`.

The strict verifier checks 15 artifact hashes, recomputes the five evaluation summaries from saved predictions, and compares their scientific values with the original reference. It does not prove that all scientific assumptions are valid. It does not verify your video, personal contributions or reflection. Do not use `--summary-only` as evidence of full reproduction; that mode explicitly skips artifact and prediction consistency checks.

Results contain three prediction CSVs, six saved ML estimators, feature tables, audits and figures. The named historical baselines are implemented in code rather than stored as estimator files. Joblib files are trusted local build outputs; the ordinary verifier hashes them without unpickling them. The reproduction script additionally reloads its newly generated local files with `audit_saved_models.py` and checks every held-out prediction, including feature order and zero clipping. Do not run that reload audit on models supplied by an untrusted party.

After primary reproduction, run `bash scripts/reproduce_exploratory.sh` to refit and verify the exploratory backtests and regenerate diagnostics. This command has passed on both macOS and a fresh Linux runner; the receipt records numerical roundoff rather than claiming byte-identical CSVs. The report includes their committed aggregate receipts; the default primary reproduction does not refit those extensions. The presentation builder is optional and requires the bundled Codex runtime; the committed PowerPoint can be edited directly without it.

For the additional historical-selection audit, run `bash scripts/reproduce_historical_selection.sh` after the exploratory command. It selects settings separately using earlier years and verifies the same outer cohorts. Appendix D describes the result and its retrospective limitations. To reproduce physical-source feasibility from the bundled public response snapshots, run:

```bash
uv run python scripts/audit_physical_sources.py --snapshot-dir docs/source-snapshots/physical --output results/physical-source-replay
```

The complete runner covers the original study, exploratory backtests/source reconciliation, earlier-only selection, the pooled/local Ridge comparison, physical inventory feasibility, the weather pilot, slide-content verification and the delivered-report integrity check. To run the weather stage separately after primary preparation, use `bash scripts/reproduce_weather.sh`. It uses pinned responses and compares identical complete-case cohorts. Report generation reads committed extension receipts; successfully generating the PDF alone does not establish that the extensions were rerun. The archive excludes bulk raw data, but includes the small physical response snapshots required for the last command.

For a single command covering every stage above plus slide-content and report-export verification, run `bash scripts/reproduce_all.sh`. It stops on any failed command. This is the same entry point used by full-data Linux CI.

## Understand the main choices

- A future concentration cannot be obtained by querying existing measurements. The forecast is conditional on the visit date and applies to established stations.
- Training, validation and testing are separated by calendar year. Preprocessing is fitted on training data. The model stays fixed during testing, while earlier test measurements may become later history.
- The seasonal baseline is station-specific; Ridge and boosting are pooled. The initial visits without three lags are excluded from the original baseline's fitting rows; an exploratory alternative checks that definition.
- MAE, RMSE and event detection answer different questions. Boosting's lower RMSE and higher primary recall do not turn the failed MAE hypothesis into a success.
- Bootstrap intervals resample paired station records. They do not address every spatial or model-selection uncertainty.
- Missing release timestamps, omitted primary weather inputs, river connectivity and winter sampling limit interpretation. Appendix E separately evaluates a limited weather pilot; it does not change the primary result. Neither geographic proximity nor a single concentration exceedance establishes an ecological conclusion.

## Complete the group's portion truthfully

Decide who explains which sections after everyone has reviewed the code and findings. Record actual contributions separately from speaking assignments. Complete the AI disclosure for all assistance used, including implementation, analysis, debugging, prose, slides and narration. Include concrete examples of what the group checked or changed, only after doing that work.

Record all members visibly and audibly participating. Verify the actual duration and evaluator access. Submit the slides actually used, the reviewed commented code and reproduction instructions, and the contribution breakdown. No submission or teaching-staff message has been sent by this workflow. The older cloud presentation is stale; use the current local draft described in `docs/presentation.md`.
