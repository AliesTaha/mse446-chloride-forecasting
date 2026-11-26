# Final-deliverable requirements and evidence

Source reviewed: *Fall 2026 MSE 446/623 Project Instructions*, saved course-audit text dated November 1, 2026. This is an audit against that document, not a new live check for later course announcements. The source states the final deadline as Thursday December 10, 2026, 6:30 p.m. and a final weight of 25% (proposal 5%). The group should verify any later announcement before submission.

The instructions describe three grading dimensions, without numeric subweights: technical quality, code quality, and presentation quality. A claim of a guaranteed grade or a fabricated point-by-point scoring rubric would not be supported.

## Required submitted artifacts

| Requirement | Current evidence | Remaining action |
|---|---|---|
| Ten-minute video or accessible video link | Timed narration draft in `docs/video-script.md` | Narration refreshed for 13 main slides; rehearse, record, verify actual duration and evaluator access |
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
| For each presented experiment: purpose, corresponding code, illustration and insight | Primary result and sensitivity sections; exploratory protocol; three report appendices | Select only experiments that can be explained clearly in ten minutes; identify code paths and distinguish exploratory analyses |
| Conclusions about the problem and ML; future directions | Baseline advantage, MAE/RMSE/event tradeoff, availability and hydrology limitations | Conclude from measured results without claiming operational readiness, causation or universal model superiority |
| AI disclosure and reflection | Group completion section reserved | Actual final content covers every tool used and effectiveness/limitations; group confirms accuracy |

Live proposal alignment was checked separately on November 26: see `docs/proposal-alignment.md`. This does not refresh the saved course instructions or establish instructor approval.

## Technical-quality acceptance checks

- **Data policy:** official public provenance is documented. The instructions caution against widely analyzed datasets, with Kaggle competition/code datasets as an example. Downloading outside Kaggle does not settle that condition. Proposal credit is not represented as separate instructor approval. Keep any actual clarification the group received.
- **Original comparison:** shared cohorts, training-only preprocessing, station eligibility based on original training data, fixed validation-selected settings, strict history, and delayed-label sensitivity. Automated receipt comparison protects the frozen scientific outputs.
- **Statistics:** paired station resampling, explicit direction of the difference, undefined metrics represented as null, and spatial/model-selection caveats. No causal claim from seasonal association or permutation importance.
- **Exploration:** earlier-year folds derive eligibility separately. Later-selected model settings make them descriptive, not independently nested confirmation. Dedicated classifier and regression thresholds are compared on identical visits; the original test is not relabeled as untouched after inspection.
- **Physical drivers:** official-source coverage audited; nearest-gauge distance is not a validated river join. Missing rainfall is not zero. No unperformed physical-feature experiment is claimed.
- **Reproduction:** distinguish cached-source replay from a fresh public download, CI's miniature offline fixture from a full-data run, and report generation from rerunning the exploratory experiments. Source manifests and actual command receipts are the evidence.

## Scope of the final handoff

The code, experiments, report, slide draft and narration are AI-assisted preparation for the group's review. Contribution credits, AI reflection, recording and course submission remain group-owned as requested. No course submission, message to teaching staff, video upload or fabricated authorship statement is part of this repository work.
