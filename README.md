# Ontario stream chloride forecasting

MSE 446 Group 7 project. Retrospective next-visit forecasts at established PWQMN stations.

## Status
Implementation in progress. No experimental findings claimed yet.

## Development
Requires uv and Python 3.12. Run `uv sync` and `uv run pytest`.
Raw public data and generated artifacts are excluded from Git. Source URLs and checksums will be recorded by the download pipeline.

## Scope
Train 2010–2020, validate 2021–2022, refit through 2022, test 2023–2025. Compare last observation, station-season median, Ridge, and histogram gradient boosting. All decisions must be frozen before inspecting test performance.

## Academic provenance
AI-assisted implementation and writing. Students must review and understand the work and provide accurate tool disclosures and individual contribution statements. No student contributions are inferred from generated code.
