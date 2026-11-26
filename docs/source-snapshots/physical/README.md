# Physical-source audit response snapshots

These four gzip files preserve the exact public ECCC GeoMet API response bodies used in the November 26, 2026 feasibility audit. They contain station inventories and a 2019 daily-data pilot, not PWQMN model-training data. Together they are approximately 257 kB compressed.

The original request URLs, retrieval times, uncompressed SHA-256 hashes and record counts are in `../../receipts/physical-source-summary.json`. Decompression must reproduce those exact hashes. Compression is only a storage choice; it does not alter or normalize the JSON responses.

After the primary reproduction has created `results/features_primary.parquet`, run from the project root:

```sh
uv run python scripts/audit_physical_sources.py \
  --snapshot-dir docs/source-snapshots/physical \
  --output results/physical-source-replay
```

This mode makes no API requests. It verifies the recorded query, each decompressed response hash, pagination and counts, and the original primary-feature hash. It then recomputes proximity, pilot selection and non-null daily coverage and compares all summary fields with the original receipt. Its provenance preserves the original retrieval dates and separately identifies snapshot replay; it does not claim a fresh inventory.

The live command without `--snapshot-dir` still queries the official API. New live results may differ. Do not overwrite the original scientific receipt with a later query merely to make a comparison pass.

Provider: Environment and Climate Change Canada. API base: <https://api.weather.gc.ca/>. Source documentation: <https://eccc-msc.github.io/open-data/msc-geomet/ogc_api_en/>. This project's distance matches are not reviewed hydrologic joins, and a non-null value is not necessarily unqualified.
