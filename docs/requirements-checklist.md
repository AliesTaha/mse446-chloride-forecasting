# Final-deliverable requirements and evidence

Source refreshed live on November 26, 2026: [Fall 2026 MSE 446/623 Project Instructions](https://learn.uwaterloo.ca/d2l/le/content/1292940/viewContent/6706992/View), both PDF pages, and the [course dropbox](https://learn.uwaterloo.ca/d2l/lms/dropbox/user/folders_list.d2l?ou=1292940&isprv=0). Both show the final deadline as Thursday December 10, 2026, 6:30 p.m.; the instructions assign 25% to the final deliverable and 5% to the proposal. The final dropbox is marked Not Submitted. The current requirements agree with the earlier saved course audit. This is a dated observation, not a guarantee against later changes.

The instructions describe three grading dimensions, without numeric subweights: technical quality, code quality, and presentation quality. A claim of a guaranteed grade or a fabricated point-by-point scoring rubric would not be supported.

## Required submitted artifacts

| Requirement | Current evidence | Remaining action |
|---|---|---|
| Ten-minute video or accessible video link | Timed narration draft in `docs/video-script.md` | Narration refreshed for 14 main slides; rehearse, record, verify actual duration and evaluator access |
| Every team member visibly participates | `docs/team-review.md` states this requirement | Group records visible, audible participation; no video has been produced or checked |
| Copy of slides actually used | Reviewed local PPTX in `deliverables/`; data-derived source and narration documented in `docs/presentation.md` | Content refreshed and rendered; group completes its section and uses the exact reviewed deck for recording |
| Commented code and reproducibility instructions | `src/chloride/`, `README.md`, `scripts/reproduce.sh`, pinned `uv.lock`, checksum manifest, tests and CI | Clean-checkout, fresh-download Linux and extracted-archive runs passed; group reviews code and packages its final reviewed revision |
| Breakdown of each member's work, separate PDF or slide ending | Completion instructions in `docs/team-review.md` | Group supplies truthful actual contributions; no member's implementation contribution is asserted |
| Generative-AI disclosure and reflection for each tool | Explicit draft status and AI-assistance statement in report; completion checklist | Group describes actual tools, uses and effectiveness in the final video/slides; proposal disclosure alone is insufficient |

The supplementary technical report is requested by the user, but is not listed as a separate required submission in the course instructions. It supports preparation and review; it does not replace the video or code explanation.

## Required video content

| Content | Evidence prepared | Completion test |
|---|---|---|
| Specific problem or hypothesis | Proposal-aligned next-visit target, >=5% MAE hypothesis and paired station interval | Final narration states target, established-station scope and unsupported hypothesis accurately |
| Data, methods and illustrated code explanation | Data audit, `docs/code-walkthrough.md`, report methods and figures, module boundaries | Video shows and explains the schema adapters, past-only feature construction, temporal split, model fitting and evaluation |
| For each presented experiment: purpose, corresponding code, illustration and insight | Primary result and sensitivity sections; exploratory protocol; six report appendices | Select only experiments that can be explained clearly in ten minutes; identify code paths and distinguish exploratory analyses |
| Conclusions about the problem and ML; future directions | Baseline advantage, MAE/RMSE/event tradeoff, availability and hydrology limitations | Conclude from measured results without claiming operational readiness, causation or universal model superiority |
| AI disclosure and reflection | Group completion section reserved | Actual final content covers every tool used and effectiveness/limitations; group confirms accuracy |

Live proposal alignment was checked separately on November 26: see `docs/proposal-alignment.md`. The separate live course-instruction refresh above confirms the deliverable requirements; neither check establishes separate instructor dataset approval.

## Technical-quality acceptance checks

- **Data policy:** official public provenance is documented. The instructions caution against widely analyzed datasets, with Kaggle competition/code datasets as an example. Downloading outside Kaggle does not settle that condition. Proposal credit is not represented as separate instructor approval. Keep any actual clarification the group received. A related-work check found a published chloride model identifying PWQMN as a data source; see the dated sources and distinctions in `docs/proposal-alignment.md`. Do not claim this data family was previously unused.
- **Original comparison:** shared cohorts, training-only preprocessing, station eligibility based on original training data, fixed validation-selected settings, strict history, and delayed-label sensitivity. Automated receipt comparison protects the frozen scientific outputs.
- **Statistics:** paired station resampling, explicit direction of the difference, undefined metrics represented as null, and spatial/model-selection caveats. No causal claim from seasonal association or permutation importance.
- **Exploration:** earlier-year folds derive eligibility separately. Later-selected model settings make them descriptive, not independently nested confirmation. Dedicated classifier and regression thresholds are compared on identical visits; the original test is not relabeled as untouched after inspection.
- **Physical drivers:** official-source coverage audited; nearest-gauge distance is not a validated river join. Missing rainfall is not zero. A separately specified weather pilot now fits two atmospheric proxies on identical complete-case cohorts, with no consistent gain; its four-site subset does not establish general effectiveness. No streamflow model is claimed.
- **Reproduction:** distinguish cached-source replay from a fresh public download, CI's miniature offline fixture from a full-data run, and report generation from rerunning the exploratory experiments. Source manifests and actual command receipts are the evidence.

## Scope of the final handoff

The code, experiments, report, slide draft and narration are AI-assisted preparation for the group's review. Contribution credits, AI reflection, recording and course submission remain group-owned as requested. No course submission, message to teaching staff, video upload or fabricated authorship statement is part of this repository work.

## Latest project feedback cross-check

The live [proposal feedback](https://learn.uwaterloo.ca/d2l/lms/dropbox/user/folder_user_view_feedback.d2l?db=418238&grpid=1320731&isprv=0&bp=0&ou=1292940), dated November 12, shows 5/5. The overall feedback asks for a specific variability measure, clearer features, consideration of physically relevant data and contaminant transport, a separate exceedance classifier, and clarity about per-station versus pooled models. The implementation defines sample standard deviation, documents its ten inputs, audits physical-source feasibility, tests a dedicated classifier on shared earlier-year visits, and explains the pooled models and station-specific baseline. A matched earlier-year supplement now directly compares pooled and station-specific Ridge; local Ridge improves MAE over pooled Ridge while the seasonal median remains better overall. Its larger-error behavior is examined without removing forecasts or retuning. Physical drivers remain omitted from the primary models. A later exploratory precipitation/temperature pilot addresses the suggestion directly on a restricted subset; streamflow and transport physics remain limitations.

The November 12 project announcement says Josh will mark the final and asks students to try to implement proposal feedback. No later project-specific change was visible among the newest twenty announcements through November 26. This review read the displayed overall feedback; it did not independently inspect annotations embedded in the submitted PDF. No staff message or submission was made.

## Technical handoff verification snapshot

This snapshot concerns prepared technical work, not completion of the group-owned submission. The current editable deck contains 18 slides (14 main plus four optional), the visual preview has 18 pages, and the reviewed report has 11 pages. Slide 14 still displays the group-completion placeholder; no recorded video is supplied in `deliverables/`.

| Check | Inspectable evidence | Scope and limit |
| --- | --- | --- |
| Full fresh-download Linux replay | `docs/receipts/primary-baseline-linux.json`, linked run at revision `5b4f853` | All technical stages passed, including baseline/gap audits and the report with 17 numeric inputs; later presentation-verifier changes are separately tested |
| Full extracted review ZIP replay | `docs/receipts/full-handoff-0fca910.json` | Revision `0fca910`, fresh Python environment, no `.git`, checksum-verified cached raw data, 154 tests and all eight stages passed |
| Current code excerpt and slide integrity | `tests/test_slides.py`, `scripts/verify_slides.py` | Current deck agrees with its specification and the named implementation function; mutations to playback order, text, charts and source code are rejected; this does not measure delivery quality |
| Current report export | `docs/receipts/report-build.json`, `docs/receipts/report-gap-review.json` | PDF and builder hashes agree; revised Appendix F visually reviewed; first ten pages unchanged in the recorded render comparison |
| Independent baseline arithmetic | `docs/receipts/primary-baseline-audit.json` | All 10,630 primary median forecasts exactly reconstructed; 45 station-median fallbacks identified; verified features are used, so raw-source reconstruction remains a distinct check |
| Row-level gap-diagnostic replay | `docs/receipts/station-gap-linux.json` | All 13,658 row assignments and fitting bounds match across macOS/Linux; supports computational reproducibility, not a causal sampling-gap effect |

The review ZIP is a versioned artifact. Later Git commits may add verification records or stricter presentation checks; do not describe an older archive as containing those later changes. The group should choose a reviewed revision, complete its own material, and package that final choice before submission.
