# Rainfall and streamflow: feasibility findings

Status: audited November 26, 2026. No physical covariates have been fitted. This is a source and matching assessment, not an experiment showing that physical drivers do or do not improve prediction.

## What is available

Environment and Climate Change Canada's [GeoMet API](https://eccc-msc.github.io/open-data/msc-geomet/ogc_api_en/) exposes climate-station inventories, daily climate observations, hydrometric-station inventories, and daily mean discharge. [HYDAT](https://www.canada.ca/en/environment-climate-change/services/water-overview/quantity/monitoring/survey/data-products-services/national-archive-hydat.html) is a historical archive; an archived measurement date is not evidence of its original publication time.

The executable audit is `uv run python scripts/audit_physical_sources.py`. It queries official endpoints, saves exact response bodies and checksums, checks pagination, and exports geographic proximity tables. The compact receipt is `docs/receipts/physical-source-summary.json`. Live API results can change; this optional inventory audit is separate from the checksum-pinned primary reproduction. The four original responses are now included as compressed snapshots in `docs/source-snapshots/physical/`. After primary reproduction, use `uv run python scripts/audit_physical_sources.py --snapshot-dir docs/source-snapshots/physical --output results/physical-source-replay` to reproduce the original findings without network access. Replay validates response/query identity and the frozen primary-feature hash before comparing the recomputed summary with the original receipt.

The inventory contained 1,119 Ontario hydrometric stations, including discontinued stations. All 438 eligible PWQMN training stations had coordinates; 327 had an inventory gauge within 5 km and 411 within 10 km. Median nearest-gauge distance was 2.32 km. **These are proximity counts, not valid river-network matches or evidence of historical discharge coverage.**

Of 1,572 Ontario climate inventory stations, 306 had daily-record date spans overlapping at least part of 2010–2025. Of the 438 PWQMN sites, 205 were within 10 km and 397 within 25 km of one of those candidates. Median distance was 10.56 km. A date-span overlap does not establish continuous precipitation records or coverage at each forecast date.

## A concrete pilot

The pilot PWQMN station, 16018410602, was selected because it has the most training-period feature rows, with station-ID tie-breaking. Test performance was not used. Its nearest hydrometric inventory candidate is 02GB008, Whitemans Creek near Mount Vernon; its nearest overlapping climate candidate is 6140942, Brantford Airport.

In 2019, the flow query returned 365 daily rows and 365 non-null discharge values. Some observations carry quality symbols, including ice conditions; non-null is not equivalent to unqualified. The climate query also returned 365 rows, but only **164 contained total precipitation**. Filling the other 201 days with zero would fabricate dry days. Brantford Airport's inventory daily span begins in December 2014, so it also cannot cover the full 2010–2020 fitting period without an explicitly justified station substitution.

## Decision for this project

Keep physical drivers out of the frozen primary experiment. The barriers are validated matching, completeness, and timing, not the absence of public data. The pilot supports a useful future experiment but does not yet justify a province-wide feature join.

A defensible extension needs:

1. A reviewed PWQMN-to-flow mapping on the same connected river reach, with upstream/downstream position and drainage area considered. Geographic nearest-neighbour matching alone is insufficient.
2. Daily completeness and quality-flag rules for each station and year. Missing precipitation remains missing; accumulated/trace values require their documented semantics.
3. Predeclared 7-day and 30-day antecedent windows ending before the prediction date, with minimum valid-day coverage and explicit missingness features. Same-day totals must not enter a forecast made before that day ends.
4. A documented availability assumption. Final revised historical values can support a retrospective analysis, but without historical release timestamps they cannot establish real-time operational performance. A lag sensitivity would remain an assumption, not proof.
5. Training-only selection of station substitutions and transformations, followed by an explicitly exploratory temporal comparison on identical eligible visits. Report lost coverage as well as accuracy; do not present a better-scoring subset as a general improvement.

The TA's physical-driver suggestion is therefore addressed with sourced evidence and a concrete implementation plan, while the report retains omitted hydrology and weather as limitations. It would be misleading to claim these sources were incorporated into the fitted models.
