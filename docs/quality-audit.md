# Extended quality audit

The initial deliverable is a working first draft, not the completion standard for this review. Baseline revision: `aba307b`. The user requested at least 16 hours of substantive review and improvement starting November 26, 2026. Duration alone is not evidence of quality. This ledger records observable work and unresolved requirements; it must not be marked complete merely because checks pass.

## Requirements and acceptance evidence

| Area | Required evidence | Current audit status |
|---|---|---|
| Proposal and rubric alignment | Map each promised analysis and deliverable to implemented behavior and actual artifact | Official final requirements mapped in requirements-checklist.md; group-owned completion remains explicit |
| Data provenance | Immutable official sources, licence, metadata interpretation, download receipts | Pinned manifest and checksum-enforced retrieval; fresh public-network clean-clone reproduction passed |
| Quality rules | Official-code interpretation, record-level reason ledger, excluded/retained counts by year and station | Record decisions and station/year exclusion ledgers generated for every scenario |
| Schema robustness | Small fixture files for both formats, invalid/unknown fields fail clearly | Legacy and modern fixtures cover schema, units, unknown codes, censoring and duplicate ranking |
| Forecast semantics | Strictly earlier data, availability lag, fitted-label cutoff, eligibility independent of test | Input contracts enforce nonnegative delay, unique station/date and past-only history; delayed labels corrected |
| Baselines | Exact definitions and fair information access; clearly disclosed initial-lag exclusion | Implementation documented; audit alternatives without rewriting original result |
| Statistical validity | Paired station uncertainty, spatial limitations, null/zero edge cases, comparator selection caveats | Paired bootstrap validated; undefined metrics explicit; spatial and selection limitations documented |
| Experiment integrity | Preserve original frozen evaluation; mark new experiments exploratory after test exposure | Original receipts preserved; separate exploratory protocol and results committed |
| Model understanding | Explain loss, features, pooled modeling, limitation of permutation importance | Worked numerical feature example and technical-defense guide committed |
| Further analysis | Training-only temporal backtests, feature ablation, error distribution and station heterogeneity | Five earlier-year folds, loss and feature ablations, classifier comparisons and station/error diagnostics implemented |
| Software quality | Clear API, explicit configuration, typed public interfaces, useful errors, modular tests | Input contracts and resolved estimator manifest added; broader interface review pending |
| Reproduction | Source hashes, clean environment, one command, automated numeric comparison | Fresh clone at 1882c5c downloaded all seven sources and passed full primary reproduction, numerical verification and 35 tests |
| CI | Unit tests plus miniature offline end-to-end pipeline/report generation | 43 passing tests; Gitless archive reproduction, fresh Linux full-data reproduction and ordinary CI passed; committed PPTX verified |
| Reporting | All figures/tables generated from one result source; no stale hardcoded findings | Report and slide charts derive from saved outputs; script refreshed; source hashes and PPTX content checks recorded |
| Slides | Editable charts, readable rendering, source notes, sufficient method/code detail | 17-slide local PPTX: 13 main plus 4 optional appendices; six editable charts, actual code excerpt and narration notes; rendered and validated |
| Teaching handoff | Team can explain data flow, assumptions, metrics, negative result and limitations | Worked walkthrough, oral-defense questions and updated timed narration committed; group rehearsal still required |
| Repository | Private, scoped files, clean history, appropriate dependency declarations, no bulky data | Private repository; direct joblib/threadpoolctl dependencies declared; incremental audit commits pushed |
| User-owned work | Contributions, AI reflection, video, course submission remain truthful and user-owned | Clearly reserved for group |

## Review findings

1. `build_features` accepts a negative availability delay, which can select a current or future target as a lag. It also accepts duplicate station/date visits, despite relying on cleaning to remove them. Public function contracts should enforce these invariants.
2. `make_model` treats every unrecognized name as boosting; a typo silently changes the requested algorithm.
3. `summarize` divides by zero when the strongest comparator is perfect, and lacks an explicit empty/nonfinite input contract.
4. Source parsing treats every qualifier beginning with `<` as censoring, although the official dictionary includes `<=>` for an approximate result. The actual original chloride snapshot does not show this code, but broader input handling is unsafe.
5. The frozen configuration does not encode the entire estimator or preprocessing configuration. Some scientifically material settings live only in source constants.
6. The initial clean-clone reproduction reused verified input files; it did not test a fresh no-cache public download in CI. That limitation is accurately described in its receipt.

## Work log

- Audit pass 1: inspected current source, tests, workflow, requirements, and frozen experiment plan. Established this ledger before expanding work. No new model selection or test-set optimization performed.

### Pass 1 completed changes

- Added feature-input contracts: nonnegative integer availability delay, unique station/date keys, datetime dates, present identifiers/targets, and finite nonnegative concentration targets.
- Added numeric station-ID validation and explicit model-name validation.
- Added regression tests for the reproduced negative-delay leakage, duplicate-date rejection, input-order invariance, malformed station IDs, and model-name typos. Suite expanded from 6 to 11 tests; all pass with lint and formatting checks.
- Initial real-data rerun failed because six modern records contain named collection sites, not numeric station IDs. The subsequent hash command read an old feature file; that was not valid rerun evidence. Corrected by distinguishing named site labels from numeric IDs and requiring successful command completion before comparing outputs.

### Next work

1. Add synthetic legacy/modern parser fixtures and replace broad qualifier-prefix logic with documented code semantics.
2. Export record-level exclusion/duplicate decisions and station/year exclusion summaries.
3. Harden statistical metrics and fully specify fitted-model configuration in run manifests.
4. Add an offline end-to-end CI fixture and executable receipt comparison.
5. Freeze a separate exploratory protocol for temporal backtests, ablation, physical-driver feasibility, and a dedicated classifier, without reclassifying already-seen test data as untouched.
6. Derive presentation and script numbers from result artifacts and add a worked code walkthrough and team explanation guide.

The 16-hour goal remains active. This pass is progress, not a completion claim.

- Follow-up verification succeeded: named modern collection sites now use a distinct `site-label:` namespace; numeric IDs retain their established formatting. All 12 tests and lint pass. A fresh successful full-data preparation produced the exact frozen primary SHA-256 `537912b564f2323703ce6aef994ac55a46d524f1895e2639fda248e92322e4c8`. The six named 2025 records do not meet original training-history eligibility, so this normalization does not change the primary forecast cohort.

### Pass 2: parser semantics and record-level audit

- Extracted a testable source adapter with explicit schema checks and original CSV data-record ordinals. Legacy and modern CSV formats are now exercised by offline fixtures.
- Read the supplied official qualifier dictionary: `<=>` means approximate result, not a detection limit. Replaced prefix-based assumptions with explicit reviewed censor codes and conservative unknown-result-call handling. The real snapshot's primary feature checksum remains unchanged after a successful full-source run.
- Added record-level decisions, exclusion reasons, and grouped station/year counts for each scenario. Every input chloride record is accounted for, including lower-priority duplicates and observations contributing to a within-date median. A source record ordinal is not misrepresented as a physical CSV line number.
- Tested missing columns, unexpected units, trace versus approximation, modern BDL, unknown result calls, original record ordinals, duplicate dispositions, and chunks containing no chloride rows.
- The suite now contains 18 passing tests. Existing clean-clone and reported test results are historical evidence; the expanded pipeline still needs its own end-to-end reproduction check after the broader audit changes are complete.

Official semantic source: `REMARK_VALUQUALIF_CODES_EN_2026.xlsx` from the Ontario catalogue, identified by the committed source-manifest checksum. Trace substitutions remain a hypothetical sensitivity analysis, not claims to recover true concentrations.

### Pass 3: statistical contracts and reproducibility assertions

- Evaluation now rejects empty cohorts, missing station identifiers, nonfinite/negative predictions, duplicate station/date keys, invalid bootstrap counts, and cluster intervals based on fewer than two stations.
- A perfect comparator yields an undefined relative improvement (`null`) and cannot support the improvement hypothesis. Precision/recall remain explicitly undefined when their denominators are zero. JSON output rejects nonfinite numbers.
- Added a resolved estimator manifest, including preprocessing parameters, loss, early stopping, seeds, package versions, feature order, clipping policy, and bootstrap settings. The imputer's NaN sentinel is represented explicitly in standards-compliant JSON.
- Recomputed descriptive metrics from all three saved prediction files and compared every metric and hypothesis result with the committed reference; all agree to rounding tolerance.
- Added `python -m chloride.verify`, which compares all scientific fields in the committed evaluation receipt with explicit tolerances and fails on missing or changed values. Environment/code provenance is intentionally excluded from numeric identity checks. The reproduction script now runs this assertion automatically.
- These additions protect the original comparison; they are not evidence that a new exploratory method has been independently validated.

### Pass 4: temporal stability, ablations, and station diagnostics

- Implemented and ran five expanding earlier-year folds forecasting 2016–2020. Eligibility is derived separately from each fold's fitting history, not from later station coverage. The fixed model settings were selected on later validation data, so these remain explicitly descriptive/exploratory backtests.
- Compared the original four methods, absolute-error boosting, three fixed feature ablations, and the median baseline using all historical visits. Across 13,814 forecast visits, original seasonal-median MAE was 23.403 mg/L, absolute-error boosting 25.681, and squared-error boosting 29.921. The original median had lower MAE than both boosting variants in every fold. No test-driven grid expansion was performed.
- Implemented a dedicated classifier with a fixed 0.5 probability threshold and exported its precision/recall curve. Pooled earlier-year recall was 76.85%, precision 79.45%, and average precision 0.8596. These figures are not directly comparable to the original 2023–2025 regression metrics; same-cohort thresholded-regression comparisons remain a reporting task.
- Added descriptive original-test error summaries by station, year, month, season, and elapsed time since the previous observation. Exported a deterministic set of station traces chosen solely by training coverage.
- Original-test station diagnostics: boosting lower MAE at 167 stations; median lower MAE at 249. The largest 107 absolute errors (ceil of 1% of visits) account for 30.84% of boosting's total absolute error. This is a diagnostic, not a reason to remove difficult observations.
- Tests now total 29, including fold-specific eligibility, probability metrics, deterministic trace selection, and grouped error counts. Source and aggregate experiment receipts are committed; bulky predictions remain generated artifacts.

### Pass 5: fair classification comparison and reproducible input retrieval

- Added classifier versus thresholded-regression event metrics on identical earlier-year visits. On 13,814 visits with 1,706 exceedances, the fixed classifier detected 1,311 with 339 false alarms; squared-error regression detected 1,322 with 453 false alarms. The classifier reduces false alarms while sacrificing 11 detections. No threshold optimization was performed.
- Added an offline integration test that writes both source CSV schemas, parses/cleans them, builds temporal features, fits both ML models and baselines, evaluates the cohort, and verifies deterministic refitting. This is stronger than isolated arithmetic tests but does not replace real-data reproduction.
- Declared directly imported joblib and threadpoolctl as direct dependencies rather than relying on scikit-learn's transitive dependencies.
- Frozen downloads now use the committed resource manifest directly. The mutable catalogue is no longer required for a cached or pinned reproduction. New downloads are checksum-verified before promotion to the cache; invalid partial files are removed, and existing checksum failures are explicit rather than silently overwritten.
- Added mocked transport tests for verified-cache reuse, cache corruption, and changed upstream downloads. All seven actual cached resources were verified using the new path.

### Pass 6: physical-driver source feasibility

- Queried official ECCC station inventories and one deterministic training-selected pilot year, saving exact response hashes and local raw responses. Added an executable audit that rejects pagination and unexpected station/year or duplicate daily results.
- Nearby hydrometric gauges exist for the training cohort, but geographic distance does not prove river connectivity or historical coverage. The nearest overlapping climate candidate for the pilot had precipitation on only 164 of 365 daily rows in 2019. Missing days cannot be treated as zero.
- Documented a source-backed plan for hydrologic matching, completeness, quality flags, antecedent windows and publication-time assumptions in `docs/physical-driver-feasibility.md`. No physical features were added to the original fitted models and no accuracy claim is made.
- Refreshed the acceptance ledger to distinguish implemented safeguards from remaining report, slides, rubric and clean-reproduction work. The extended goal remains active.

### Pass 7: report consistency and render validation

- Corrected stale statements that the dedicated classifier had not been trained. Preserved the original 2023-2025 comparison and labeled the three extension appendices as exploratory, including the later-selected-setting limitation.
- Primary seasonal and event counts now come from saved numeric outputs. Earlier-year comparisons, ablations, classifier decisions, station heterogeneity and physical-source feasibility derive from committed receipts, explicitly distinguished from fresh primary outputs.
- Added six report figures in total, including earlier-year stability and same-cohort missed-event/false-alarm comparisons. Added a source-hash manifest identifying all nine numeric inputs.
- Added a PDF-generation test that deliberately changes event counts and confirms the prose updates. CI now installs the report group. All 35 tests pass.
- Rendered and visually inspected all eight report pages, then rechecked the changed chart pages after adding the exploratory figures. No clipping or overlap observed. Presentation/script refresh, final rubric reconciliation and fresh clean-checkout reproduction remain pending.

### Pass 8: fresh public-network reproduction and requirements reconciliation

- Cloned the private GitHub quality-audit branch at 1882c5c into a new temporary directory with no data cache. The documented command downloaded all seven official resources, verified hashes, rebuilt features and all primary sensitivity predictions, generated the eight-page report, and passed 35 tests with exit code zero.
- All scientific receipt fields passed comparison for primary, lag30, censor-half and both common-cohort views. Primary feature bytes, all three prediction CSVs and validation-importance bytes match the existing results exactly. The compact receipt records hashes, command, commit and limitations.
- GitHub CI for the same code commit passed. This is same-host macOS full-data reproduction plus Linux offline CI, not full-data cross-platform equivalence. Exploratory fits are not rerun by the primary script.
- Re-read the saved official course instructions and added a requirement-by-requirement checklist. Actual video recording/access, actual contributions and AI reflection remain group-owned. Slide/script consistency and final handoff remain unfinished; no claim of full goal completion.

### Pass 9: presentation and narration refresh

- Existing Spaces connection was unavailable; reconnect attempts returned an authorization/task error and the prior Artifact Session was closed. Used the presentation skill's local PowerPoint fallback. The old cloud deck is explicitly marked stale, not claimed updated.
- Prepared 13 main slides plus four optional appendices. Refreshed the narration (1,033 technical words) with an actual indexing-code explanation, original findings, sensitivities and exploratory results. The group-owned disclosure/contribution section remains intentionally incomplete.
- Slide numbers and six charts derive from saved evidence, with input hashes. Charts use six-decimal presentation values and one-decimal display labels. Embedded editable workbook snapshots preserve these literal values; no source workbook formulas are claimed.
- Inspected all 17 slides. Final exported PPTX reimported and rendered identically pixel-for-pixel to the reviewed authoring renders. Package, geometry, font and native-chart/workbook checks pass; all 17 titles/source notes, 13 narration notes and six native chart data sets match the content specification. Native PowerPoint opening was not tested.
- Committed the small reviewed PPTX in deliverables so it is available from a clone. Added exact fallback status, editing/build instructions, and artifact checks. Group rehearsal, final handoff packaging and the broader audit remain in scope.

### Pass 10: artifact-bound verification and teammate handoff

- Found that the earlier verifier compared summaries only; an accidentally modified prediction CSV could coexist with a passing summary. Evaluation now records hashes for all 15 feature/prediction/model/config/chart-input artifacts, hashes of source modules, and Git worktree status. The summary is written last.
- Strict verification checks all files and recomputes the three scenario summaries and two common-cohort views from serialized predictions before comparison to the frozen reference. An explicit summary-only mode reports its narrower scope. Regression tests cover absent manifests, altered bytes and changed predictions even when their checksum is refreshed.
- Full clean-checkout replay at a5a9924 passed all 38 tests and all frozen scientific comparisons, with an empty worktree status. This run reused the previously verified source cache; it is not mislabeled as another fresh-network download.
- Corrected integer station-ID normalization after reproducing an AttributeError. Full data preparation after the correction preserves the frozen feature checksum and all 15 artifacts remain byte-identical to the clean run.
- Corrected clone instructions to select quality-audit instead of silently checking out the older main branch. Added teammate-oriented start-here instructions and committed the reviewed supplementary report alongside the editable deck. No group reflection, contribution or video claims have been filled in.

### Pass 11: Linux feature-portability diagnosis

- Added a fresh Linux full-data gate. It downloaded and verified all seven inputs and produced identical data-audit counts, but the primary Parquet byte hash differed. The gate correctly stopped before model fitting.
- Downloaded the failed runner's feature table rather than weakening the check. Shape, dtypes, schema metadata and all non-calendar columns are identical. Only month_sin and month_cos differ, with maximum absolute difference 5.55e-17: a platform libm rounding difference.
- Replaced runtime trigonometry with the twelve original frozen values. Repairing those two columns in the Linux table reproduces the exact original Parquet bytes. The local full-data rebuild and strict artifact/prediction verification also pass unchanged.
- Added a mathematical-equivalence and exact-value regression test. A new Linux end-to-end run is still required; do not treat this local repair proof as a completed cross-platform reproduction.

### Pass 12: verified full-data Linux reproduction

- GitHub Actions run 45878624804 at 3d98831 completed successfully on Ubuntu x86_64 with fresh public downloads. Primary feature bytes match the original Mac snapshot. All five scientific views agree within the unchanged reference tolerances, strict 15-artifact verification passes, and all 39 tests pass.
- Downloaded the run's evaluation, verification and feature artifacts and independently compared them with the local results. No scientific differences found. The Linux-generated PDF was not separately visually reviewed, and exploratory fits were not rerun by this workflow.
- Packaging review identified a remaining issue: evaluate currently calls Git directly, so a plain source ZIP without .git would fail. Fix archive provenance and verify an extracted archive before calling the review package reproducible. This is pending work, not a reason to submit a broken archive.

### Pass 13: source-archive support

- Replaced unconditional Git calls with explicit checkout, archive-marker and unavailable provenance modes. Exact source hashes remain recorded; an archive revision marker does not claim that extracted files are unedited. An unrelated enclosing repository is never accepted as the project's Git root.
- Added Git export-substitution for SOURCE_REVISION and tests that create a real archive, extract it without .git, handle missing Git executables, preserve dirty status, and reject parent-repository attribution. All 43 tests pass.
- Added a review-package command that requires a clean committed revision, checks required deliverables and the expanded revision, refuses output overwrite, and excludes local data/environments/results/Git internals. Full execution of the extracted project is still required before calling that package verified.

### Pass 14: extracted review archive verified

- Exported revision 4f174cc as a 582,805-byte ZIP with source, tests, dependencies, instructions and reviewed deliverables. The archive excludes Git internals, environments, raw data and generated result folders. Its expanded SOURCE_REVISION equals the packaged commit.
- Extracted it into a new directory without .git, installed a new environment, supplied the previously verified raw-data cache, and ran the complete reproduction command. It exited zero, recorded archive-marker provenance, passed all five scientific comparisons and 15 artifact checks, generated a report and passed 43 tests.
- A fresh public-download Linux run at the same code revision also passed (45879168407). Packaging and execution receipts distinguish these acquisition paths. The ZIP remains a review draft because the group owns the final reflection, contribution statement and recording.

### Pass 15: serialized estimator replay

- Loaded all six trusted local saved estimators after validating the 15-artifact manifest. Each restored pipeline includes preprocessing and the expected feature order. Every clipped prediction equals its recorded CSV value exactly: 10,630 rows per primary and lag30 model and 10,714 per censor-half model. No fitting was performed.
- Bound the replay receipt to the evaluation and artifact hashes, with the original model-training revision distinguished from this later audit. Extended the offline pipeline integration test to exercise serialization, inference and missing-coordinate imputation.
- This verifies saved-model portability within the tested environment, not real-time data availability or operational deployment validity.

### Pass 16: live proposal alignment

- Read the current group proposal through Google Docs and compared its original commitments against code and evidence. No live document edits were made. Recorded the cyclic calendar encoding, feature-eligible baseline fitting population, delayed-label correction and explicit exploratory extensions.
- Confirmed that the current proposal does not mention Kaggle and does retain the eligibility-confirmation caveat. Its historical topic-exploration AI disclosure does not describe the later project assistance; final disclosure remains group-owned.
- Updated the requirements checklist to reflect completed clean-checkout and archive verification rather than leaving those checks incorrectly marked pending.

### Pass 17: exploratory reproduction gate

- Added a single command that verifies primary inputs, refits the five earlier-year folds and regenerates diagnostics. A separate verifier checks output hashes, recomputes all fold and pooled metrics from the saved forecasts, reconstructs the classifier precision–recall curve and compares the two scientific summaries with the committed references.
- Local replay passed for all 13,814 forecasts. Added failure cases for altered predictions, wrong fitting years, missing folds, invalid probabilities, modified file bytes and a corrupted curve even after its checksum is refreshed.
- Extended the fresh Linux full-data workflow to rerun these experiments. Its new cross-platform result is pending; local success alone does not prove it. The physical-source coverage audit is not rerun by this command.

### Pass 18: full exploratory Linux replay verified

- GitHub Actions run 45880381400 at 5f90135 passed fresh official downloads, the primary pipeline, all 47 tests and the exploratory replay. A clean local run of the same revision also passed with cached inputs.
- Downloaded the Linux artifacts and independently reran the exploratory verifier. All five folds, 13,814 forecasts, fold/pooled regression and event metrics, precision-recall curve and diagnostic summary match the fixed scientific references.
- Cross-platform CSV bytes differ. Column-by-column comparison finds only Ridge roundoff (maximum 1.59e-11 mg/L) and 14 classifier probabilities (maximum 6.94e-18), with corresponding curve thresholds. All columns agree within the pre-existing relative/absolute tolerances; event decisions and reported conclusions are unchanged. No tolerance was relaxed.
- The durable receipt records both acquisition paths, clean source provenance, hashes and numeric discrepancies. This run does not reproduce the physical-source feasibility audit or visually inspect the Linux PDF.

### Pass 19: physical-source snapshot replay

- Found that the feasibility audit's exact API responses existed only in ignored local results. Included four original public responses as approximately 257 kB of deterministic gzip snapshots, retaining original request URLs, retrieval times and decompressed checksums. No bulk PWQMN data were added.
- Added offline replay with exact query/response/count checks, pagination rejection and the frozen primary-feature hash. It recomputes station proximity, training-selected pilot and non-null daily coverage, then compares all fields with the original scientific receipt. Live querying remains available and is labeled separately.
- Local replay passes with all original findings unchanged; all 50 tests pass. Tests cover query drift, altered response bytes, pagination, count mismatches and great-circle distance. The Linux snapshot replay is newly added to the full workflow and is still pending.

### Pass 20: all-path archive and live requirements verification

- Exported clean revision 3004d3a as an 857,742-byte review ZIP. Extracted it without Git, installed a new environment, copied the verified primary source cache and ran primary reproduction, exploratory reproduction and physical snapshot replay. All three commands passed; all 50 tests passed. Archive-marker provenance identifies the correct source revision.
- Fresh Linux run 45880990868 passed the same three paths. Downloaded its physical summary and proximity tables, checked their hashes and independently compared the physical findings with the original receipt. The physical audit uses pinned snapshots in both cases, not a newly queried inventory.
- Refreshed the two-page instructions, final dropbox and displayed overall proposal feedback in live LEARN. Deadline remains December 10 at 6:30 p.m.; final is 25% and not submitted. The latest project announcement asks groups to implement feedback. Updated the requirements checklist with live links and the explicit remaining limit: submitted-PDF inline annotations were not independently inspected in this pass.

### Pass 21: presentation rubric and visual integrity

- Found that the main narration described the dedicated classifier while its chart was optional appendix material. Moved that comparison into the main presentation and added a common-cohort sensitivity chart. The deck now has 14 main slides and three optional appendices, with seven native editable charts. A purpose/code/illustration/insight map supports rehearsal.
- Refreshed narration to 1,066 technical words across nine planned minutes, followed by the group's own final minute. These are planning counts, not a measured recording. The reflection/contribution placeholder is now slide 14.
- Visual review caught automatic truncation of the new bar axis at 20 mg/L. All bar axes now explicitly start at zero; percentages end at 100. Strengthened exported-content checks to verify exact body/code text, exact narration, chart labels, chart values, slide count and zero baselines. Negative tests deliberately corrupt these fields. All 56 tests pass.
- Reviewed all 17 slides and the corrected sensitivity chart at full size. All final-export reimported renders match the authoring images pixel-for-pixel. Native PowerPoint has not been opened. The existing review ZIP predates this slide revision; the committed PPTX is newer.
- The submitted proposal PDF download was blocked by the browser client. Displayed overall feedback was verified previously, but inline annotations remain unverified. A local proposal draft is not substituted for the actual annotated submission.

### Pass 22: readable slide builder and safe rebuilds

- Rewrote the dense JavaScript renderer and builder into readable blocks with descriptive names, shared colors and comments explaining axis and workbook decisions. The refactored authoring renders are pixel-identical to the reviewed deck on all 17 slides, and exported semantic/package/layout checks pass. The committed reviewed PPTX remains unchanged.
- Found that the old builder could overwrite previous previews before the finalizer rejected an existing final export. The builder now checks both output locations before writing. Explicit attempts to reuse a build name and an export-only name fail while preserving all existing bytes and modification times; a new build directory is not created on export conflict.
- Confined temporary chart-workbook staging to ignored results, and added JavaScript syntax checks to GitHub CI. Source hashes and the concrete no-overwrite evidence are recorded in the refactor receipt.
- Recorded the previously completed 2b13e34 archive check: all 56 offline tests and full deck-content verification passed after extraction. That package includes the revised presentation; this later code-only refactor is available in GitHub.

### Pass 23: independent target provenance and extreme-error traces

- Reconciled every one of the 10,630 primary test targets with the two checksum-pinned modern source files using a separate standard-library CSV reader and the declared quality/duplicate rules, without calling the experiment's adapter or cleaner.
- Traced the twelve largest boosting errors to original source records, units, methods and qualifiers. Independently reconstructed the three earlier concentrations, mean, sample standard deviation and elapsed days. All six history-derived features match for all twelve cases.
- The traced records use mg/L with blank qualifiers and one selected target record each. No parser/unit-conversion discrepancy was found. Laboratory accuracy and actual release timing remain unverified; no observations were removed or models retuned.
- The twelve visits contain 8.22% of absolute loss and 41.09% of squared loss, illustrating RMSE sensitivity without claiming that every comparative model difference is explained. Added source-corruption/quality-priority and temporal-boundary fixtures. All 59 tests pass; fresh Linux integration is pending.

### Pass 24: source audit Linux confirmation and next protocol

- Fresh Linux workflow 45883160311 at 2cbaef3 passed all primary/exploratory/physical reproduction steps and the new source reconciliation. Downloaded its detailed source audit and independently compared every scientific field with the local receipt; all agree within the unchanged tolerances. All 59 tests passed in the workflow.
- Recorded a separate earlier-only hyperparameter-selection protocol before execution. It addresses the later-selected settings in the earlier-year exploratory backtests. The extension remains unexecuted at this checkpoint and cannot be presented as a new result or untouched confirmation.

### Pass 25: earlier-only model selection and report evidence

- Executed the previously committed protocol: 70 inner candidate fits across five chronological folds, retaining exactly 13,814 earlier-year forecasts. Pooled boosting MAE improves from 29.92 to 28.30 mg/L; the seasonal median remains lower in every fold and at 23.40 pooled. Original primary results remain unchanged.
- Added selection-grid, chronology, winner and cohort checks, including a test that changing the last outer outcomes cannot change selection or predictions. Fresh Linux workflow 45884092746 at 0ac08aa reproduced all pipelines; downloaded historical outputs independently pass the local verifier with unchanged tolerances.
- Added Appendix D to the report, with receipt-bound figures and prose for selection timing and independent source reconciliation. Reviewed all nine rendered pages and the new appendix at full size. Updated the reviewed PDF; the presentation remains its accurately labeled fixed-setting comparison. The older review ZIP predates this extension.

### Pass 26: current archive handoff execution

- Exported clean revision 10a62cd to a 973,916-byte ZIP containing 110 entries, including the nine-page report and historical selection code/receipts. Added those files to the package completeness checks and documented all four reproduction stages.
- Extracted outside the repository, installed a fresh environment and copied the checksum-verified raw source cache. Primary, exploratory/source reconciliation, historical selection and physical snapshot replay all completed successfully. All 65 tests passed; all four recorded provenance objects identify the archive revision without claiming a Git checkout.
- Independently verified the packaged slide content: 17 slides, 14 main narration sections and seven native charts. The regenerated report has nine pages and identical extracted text to the reviewed draft except for the expected source-revision/provenance field. This does not claim a new visual review of the regenerated PDF.
- Recorded archive hash, command exits, output verification receipts and log hashes. Added a code-walkthrough explanation of the two historical-selection procedures and their distinct leakage assumptions. That later documentation expansion is in GitHub; the tested ZIP remains pinned to 10a62cd.

### Pass 27: holdout-date verification gap

- Constructed four corrupted prediction fixtures with identical numeric values and consistently altered dates across every scenario. After refreshing file hashes, the old verifier incorrectly accepted training-period dates, future dates, an invalid string and a missing date because metric and shared-cohort comparisons were unchanged. All four regression tests failed before the fix.
- Added explicit ISO date parsing and the declared inclusive 2023–2025 holdout boundary to primary artifact verification. If a year column is present it must match the date; a fifth test covers this disagreement. This gate does not change model fitting, predictions, reference values or numerical tolerances.
- All 70 tests, lint and formatting checks pass. The strengthened verifier passes all original local artifacts and scientific comparisons. The previously tested review ZIP remains pinned to 10a62cd and predates this verification improvement; the latest source is on quality-audit.

### Pass 28: analytical uncertainty check and explanation

- Reviewed the presentation's uncertainty claim against the implementation. Added a hand-calculable two-station case with unequal visit counts: paired visit-weighted difference 7.5 mg/L, versus 5 under equal station weighting. Whole-station bootstrap draws give only 0, 7.5 or 10. The test checks the intended interval endpoints, row-order invariance and replication invariance.
- This is a correctness test with an analytical answer, not another experimental result. It strengthens the earlier constant-error fixture, which could not distinguish station weighting from visit weighting. The existing implementation passes without any change to the scientific computation.
- Added the worked table and explanation to the group code walkthrough. All 71 tests, lint and formatting pass. Fresh Linux run 45885342818 has passed primary reproduction with the strengthened date checks; remaining stages are still running at this checkpoint.

### Pass 29: portable slide preview and Linux date-gate confirmation

- Full-data Linux workflow 45885342818 at 2db1ab5 completed successfully after adding the explicit holdout-date checks. All primary, exploratory, historical-selection and physical snapshot stages passed. This verifies the changed gate on fresh public downloads without changing scientific references.
- Neither PowerPoint nor Keynote is installed at their standard application paths; native application validation remains unclaimed. Added a bookmarked 17-page PDF from the reviewed final-export slide renders for browser/PDF-viewer reading.
- Re-rendered every PDF page with Poppler and reviewed both contact sheets plus the uncertainty page at full size. Saved the input image hashes, PPTX/specification hashes and pixel-difference measurements. Clearly documented raster resolution and the absence of editable text/charts/notes. Slide 14 still requires group-authored content.

### Pass 30: independent reconstruction of the complete primary history

- Extended the independent CSV audit beyond modern held-out targets and twelve selected histories. A separate raw reconstruction across all four measurement files obtains the same 50,425 cleaned visits from 50,909 chloride records, with 338 exclusions, and checks all 48,168 primary feature rows.
- All targets, three lags, mean, sample standard deviation, elapsed days and most recent historical dates agree. Coordinates/calendar values and sensitivity scenarios remain outside this independent reconstruction; laboratory truth and release timing remain unverified.
- Added analytical legacy quality/duplicate fixtures and corrupt-target/lag/variability/date cases. All 77 tests pass. Executed the full audit at clean revision db9b9a0 and saved its source/code/feature hashes. Integrated it into exploratory reproduction and the Linux artifact upload; fresh Linux confirmation is pending.

### Pass 31: related-work context and precise novelty claims

- Found published Ontario chloride ML precedents, including a 2021 Grand River paper whose indexed publisher data-availability statement identifies PWQMN. Recorded primary-source links, access limits and differences in information sets/evaluation; the full publisher page was blocked, so no full-text reading is claimed for that paper. Read the separate 2025 Lower Whitemans Creek study's accessible full methods.
- Added concise related-work context to the report and proposal-alignment notes. The project's contribution is its reproducible chronological baseline comparison; no first-ever application, exhaustive novelty search, absence from Kaggle, instructor approval or cross-paper performance superiority is claimed. Original experiment/results remain unchanged.
- Rebuilt the nine-page report, visually inspected the revised sources page and confirmed the other eight rendered pages are pixel-identical to the prior reviewed version. Report smoke test passes. No staff message or live proposal edit was made.

### Pass 32: full-history Linux confirmation and sampling-mix caveat

- Fresh Linux workflow 45886072887 at 3253f71 passed all pipelines including complete primary-history reconstruction. Downloaded its audit and independently compared every scientific field against the local reference; 50,425 visits and 48,168 feature rows agree. Saved a separate Linux receipt.
- Quantified annual station/visit/season coverage from checksum-bound inputs. The 2020 earlier-year cohort has no summer visits and 32.6% winter observations, versus 6.6% winter in 2019. Added this material qualification beside the report's annual error chart, without attributing a cause or changing the experiment.
- Added the reproducible sampling audit to the exploratory command and Linux artifact upload. The report binds the new receipt as its twelfth input and remains nine pages. The changed page was rendered and visually reviewed; all 77 tests pass. The newly integrated sampling command awaits fresh Linux confirmation.

### Pass 33: one-command complete technical reproduction

- Added `bash scripts/reproduce_all.sh`, which runs the primary, exploratory, historical-selection and physical-snapshot stages followed by packaged slide-content verification. It stops on any failed stage and identifies the command in the log. Full-data CI now uses this same entry point; individual commands remain available.
- Made the sampling audit compare its scientific results against the committed reference before writing a success output. Report generation still reads committed extension receipts; that is distinguished from actual refitting in the instructions.
- Executed all five stages successfully at clean revision 5d87aff using the verified local source cache. All 77 tests passed, all original scientific comparisons passed, complete-history reconciliation covered 48,168 feature rows, and all 17 slides passed content checks. Saved output/log hashes and scope limits. Fresh Linux execution of the new entry point is pending.

### Pass 34: current single-command handoff archive

- Exported clean revision de26f0f as a 1,832,533-byte ZIP with 122 members, including the current report, slide visual preview and expanded audit commands. Its SHA-256 is bc435007f021e4a6d09a5a164fefbc8f32ab39e3c46e604bada011d83a2f5b7f.
- Extracted outside Git, copied the verified raw cache, installed a new environment, and executed `bash scripts/reproduce_all.sh` successfully. All five stages and 77 tests passed. Primary, historical, physical and both expanded audit provenance records correctly identify the archive revision.
- Regenerated report text matches the reviewed nine-page report except for its expected revision/provenance field. The packaged PPTX passes slide-content verification. Saved archive/output/log hashes and scope limits.
- Fresh Linux workflow 45886903991 at the same revision also completed the single-command reproduction successfully. The receipt distinguishes that acquisition path from the local cached archive run. This technical verification does not complete group-owned disclosure, contributions, recording or submission.

### Pass 35: readable evaluation and completion output

- Replaced three long one-line evaluation JSON dumps with aligned scenario tables showing visit/station counts and model MAE/RMSE. The half-limit scenario explicitly identifies substituted targets and points to the common-cohort results. Full-precision JSON, all scientific calculations and artifact manifests remain unchanged.
- Added a concise terminal completion message after the full runner's final verification stage, preserving fail-fast behavior. It distinguishes technical completion from group-owned review and recording.
- Exercised the formatter on all three actual saved scenario summaries and checked the displayed values against their receipt. Lint, formatting and Bash syntax checks pass. This is an output-only change; the previously verified archive remains pinned to de26f0f.

### Pass 36: repository landing branch and stale handoff instructions

- Verified that GitHub still opened the original `main` draft by default. Set `quality-audit` as the default branch and checked both GitHub metadata and the remote HEAD symbolic reference. The repository remains PRIVATE; no branch history was deleted or rewritten.
- Found and corrected stale text in `deliverables/README.md`: the current deck has 14 main slides and three appendices, the group section is slide 14, and the report has nine pages. Added the PDF slide preview to that local index. Checked the actual slide-14 XML title against the current specification.
- Searched current user-facing Markdown for the obsolete counts and group-slide instructions; no other current occurrences remained. Historical audit entries retain their dated descriptions. This documentation repair prevents the group from editing the conclusion slide by following outdated directions.

### Pass 37: validated package publication and failure cleanup

- Found that the exporter wrote the final ZIP before validating required contents and could overwrite an existing JSON receipt. Refactored it to stage the ZIP and receipt in a temporary destination-side directory, validate first, then publish complete files without replacement.
- If receipt publication fails, only the newly linked ZIP is rolled back; a concurrently created receipt is preserved. Normal error paths clean up staging files. This does not claim a two-file transaction across abrupt process termination.
- Four real-miniature-Git tests cover successful publication/hash matching, refusal to replace an existing artifact, missing-required-file failure without a final ZIP, and a simulated receipt collision. Tests skip when Git is unavailable; scientific archive reproduction remains independent of Git installation.
- All 81 tests, lint and formatting checks pass. Scientific data, model calculations and delivered report/slide contents are unchanged.

### Pass 38: geographic-block uncertainty sensitivity

- Committed the exploratory protocol before execution, then evaluated all eight combinations of 1- and 2-degree cells and shifted boundaries. All 10,630 visits at 416 stations are retained with exact coordinate joins. Whole-cell paired bootstrap draws preserve visit weighting.
- The observed median-minus-boosting MAE difference remains -2.075 mg/L. One of eight intervals includes zero (2-degree cells, latitude origin 0 and longitude origin 1); all partitions are reported. Angular cells do not establish hydrological connectivity, a dependence range or independent blocks. This extension does not replace the primary hypothesis test.
- Added analytical unequal-cell-size, row-order, missing-coordinate, conflicting-coordinate and single-cell checks. All 85 tests and lint pass. The complete runner now verifies the spatial result against its committed reference; fresh Linux confirmation is pending.
- Integrated the qualification into the nine-page report and README. Visually reviewed the revised uncertainty page with both charts intact. The presentation retains its original station interval and spatial limitation; the evidence map explicitly identifies the supplementary result rather than claiming a slide update.

### Pass 39: complete predictor reconstruction and spatial Linux confirmation

- The full replay at b1c2796 passed locally using verified cached data and on fresh GitHub Linux downloads (run 45888622343). Downloaded the Linux spatial receipt and compared all eight partitions against the local reference with unchanged tolerances; no scientific differences were found.
- Extended the independent primary audit to read catalogue coordinates separately and reconstruct calendar encodings from dates. At clean revision 6baa7e8, all 48,168 rows matched latitude, longitude, month sine/cosine and year, alongside the already checked history and target fields. All ten model predictors are now covered by independent reconstruction. Exact frozen calendar bits remain protected by the original checksum.
- Added analytical quarter-year checks and corrupted-feature cases, duplicate/conflicting coordinate examples and a missing-coordinate case. All 93 tests pass. Corrected an older protocol sentence that incorrectly described coordinate conflicts as fatal in preprocessing; the actual rule leaves them missing. No production feature or model result changed.
- This closes a transformation-consistency gap, not uncertainty about historical station relocation or laboratory truth. Fresh Linux confirmation of the newly expanded independent audit is pending.

### Pass 40: current archive replay and weather-extension protocol

- Exported 5b5bc49 as a 1,848,506-byte, 129-member ZIP; SHA-256 9f784dd1e83bc7e71cc229c0736c6b86ac67922f8e29137be361f2b64ce58a50. Extracted outside Git, installed a new environment and passed the complete runner using the verified raw cache.
- Fresh public-download Linux run 45889029365 at the same revision also passed. Downloaded its outputs; both Linux and extracted-archive independent reconstructions match the reference across all 48,168 predictor rows. Saved a receipt distinguishing the acquisition modes.
- Committed a separate weather-feature pilot protocol before acquiring additional weather series or fitting models. It defines a training-coverage-selected pilot, nearest-station and distance rules, complete seven-day weather windows ending two dates before a visit, identical comparison cohorts and explicit insufficiency gates. This addresses a remaining physical-driver gap without representing feasibility as a completed model experiment.
- Official ECCC documentation confirms the relevant fields and notes that climatological days may include the following morning. The date gap is an assumption about usable history, not evidence of historical publication availability. No new weather-model result is claimed at this checkpoint.

### Pass 41: fixed weather acquisition and initial comparison

- Implemented the prespecified pilot selection, daily-response validation and complete d-8..d-2 windows. Analytical tests cover early-only ranking, nearest-ID ties, training-span requirements, missing days, flags, duplicate response dates and exclusion of recent days.
- Acquired and pinned seven official climate series, 4,026 dated rows each, for the sixteen qualifying matches among twenty selected water-quality stations. Compressed snapshots total under 1 MB; acquisition provenance records a clean 222801d checkout. No station was replaced for poor weather coverage.
- Implemented identical-cohort seasonal-median, original-feature boosting and weather-augmented boosting comparisons. Clarified the two-station gate for both fitting and forecast cohorts before fitting. Target perturbation tests prove that forecast-label changes cannot change predictions. All 106 tests pass.
- Clean run f8fc9d1 yielded 359 weather-complete rows among 1,846 matched primary rows and 179 forecasts at four stations. Weather improved MAE in three folds and worsened it in two; pooled MAE 198.24 versus 198.08 mg/L provides no consistent gain, while median MAE was 136.85. Full results and selection limits are saved separately. Independent output verification, Linux replay and report integration remain pending.

### Pass 42: weather verification and report integration

- Added a verifier that regenerates pinned station/window inputs, reconciles the saved cohort and station/year/season coverage ledger, checks exact forecast identities and baseline values, recomputes all annual/pooled metrics and compares the frozen reference. It does not independently refit boosting or prove historical publication timing.
- Tests deliberately change a weather predictor, forecast date, row count, boosting prediction and baseline, then update the artifact hash. Each is still rejected. All 112 tests pass. The full runner and Linux artifact upload now include the weather extension; the fresh run is pending.
- Added a data-derived Appendix E and annual chart to the ten-page report, with per-year sample sizes. Revised primary/physical-source scope statements and documentation to distinguish the unchanged primary models, inventory audit and fitted weather pilot. Reviewed rendered pages 4, 8 and 10 with no clipping.
- The editable presentation still requires a narrow scope correction in its physical-source appendix and a refreshed visual preview; no updated slide verification is claimed here.

### Pass 43: preserved editable charts and corrected presentation scope

- Downloaded the successful df1094d Linux weather outputs and compared all scientific summary fields with the local reference; no differences were found at unchanged tolerances. Saved a separate receipt distinguishing fresh PWQMN acquisition from pinned weather replay.
- Imported the existing editable deck for a narrow edit to slide 16, plus scope/source notes and the primary-model wording in slide 13 narration. Preserved the original layout. The main technical script is now 1,067 words; planned timing is unchanged and still requires rehearsal.
- Artifact Tool export dropped original chart-workbook relationships. The finalizer rejected that candidate. Restored all 21 original chart, relationship and embedded workbook parts after verifying unchanged slide-to-chart targets; no replacement snapshot or data value was substituted. The repaired export passes package/layout/import and all seventeen-slide content checks.
- Reimported and rendered the final file. Slide 16 is the only visual change; the other sixteen slides match the previously reviewed renders pixel-for-pixel. Regenerated the seventeen-page PDF preview and confirmed the same page-level comparison. Reviewed the changed page at full size. Native PowerPoint execution remains unverified; the group section remains incomplete.

### Pass 44: weather handoff replay and explained coverage loss

- Exported e084ca3 as a 2,665,228-byte, 151-member archive with SHA-256 8617b736b7ba09d46fd61b74108748b817768966c2346ffd14481a483fc4208b. A fresh extracted environment passed all six stages and 112 tests using the verified PWQMN cache and packaged weather snapshots. Fresh-download Linux run 45891226889 at the same revision also passed. The archive is pinned; later teaching notes and diagnostics are outside it.
- Added a hand-calculable weather-window walkthrough, including missing-day behavior, cohort identity and the direction of the paired MAE subtraction. This is supplementary preparation, not an added timed narration segment.
- Diagnosed weather selection losses from the pinned sources without changing the experiment. Two climate series have no mean-temperature values; their matched visits total 579. Georgetown WWTP contributes 761 matched visits but no complete windows; accepted measurement pairs occur on only five Saturdays and five Sundays in the queried series. These are observed patterns, not inferred observing-policy explanations.
- Saved a reproducible source-quality ledger and reference, integrated it into the weather runner, and added the explanation to report Appendix E. The report binds the fifteenth input receipt and remains ten pages; the changed page was rendered and reviewed. Model predictions and metrics are unchanged. The new diagnostic's Linux replay is pending.

### Pass 45: saved-estimator round-trip verification

- Fresh Linux run 45891726216 at cdafd9e passed the full pipeline including the source-quality diagnostic and its committed reference comparison. This validates the integration without changing weather model results.
- Added a separate trusted-local-model reload audit. It verifies existing artifacts before deserialization, aligns exact held-out feature/prediction cohorts, checks stored feature names/order and reproduces the documented zero clipping. The ordinary scientific verifier still does not deserialize estimators.
- At clean revision a86de33, all six saved model files reproduced all 63,948 model/scenario prediction values exactly. The audit records 167, 174 and 194 clipped negative Ridge values across the three scenarios, and three clipped boosting values in the censoring scenario; these are existing postprocessing behavior, not a new correction.
- Analytical serialization/clipping, reordered-feature, missing-row, duplicate-row and changed-target tests pass; the full suite has 118 passing tests. Integrated the audit immediately after primary generation/verification, with its output uploaded by CI. The newly integrated command awaits fresh Linux confirmation.
