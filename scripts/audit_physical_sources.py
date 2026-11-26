"""Inventory physical-driver sources; proximity is not a valid hydrologic join.

This audit does not modify model features or select models. Raw API responses
are retained locally with hashes; compact findings are suitable for a receipt.
"""

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import requests

BASE = "https://api.weather.gc.ca/collections"
OUT = Path("results/physical-source-audit")


def fetch(collection, filename, **params):
    """Save the exact response, refusing silently truncated inventories."""
    response = requests.get(
        f"{BASE}/{collection}/items", params={"f": "json", "limit": 10000, **params}, timeout=60
    )
    response.raise_for_status()
    data = response.json()
    if any(link.get("rel") == "next" for link in data.get("links", [])):
        raise ValueError("Response paginated; narrow the audit query before using it")
    (OUT / filename).write_bytes(response.content)
    receipt = {
        "url": response.url,
        "retrieved_utc": datetime.now(UTC).isoformat(),
        "sha256": hashlib.sha256(response.content).hexdigest(),
        "records": len(data["features"]),
        "local_file": str(OUT / filename),
    }
    return data["features"], receipt


def nearest(sites, candidates):
    """Great-circle nearest points, with no claim of catchment connectivity."""
    if not candidates:
        raise ValueError("No candidate stations")
    coords = np.radians([f["geometry"]["coordinates"] for f in candidates])
    rows = []
    for row in sites.itertuples():
        lon, lat = np.radians([row.longitude, row.latitude])
        a = (
            np.sin((coords[:, 1] - lat) / 2) ** 2
            + np.cos(lat) * np.cos(coords[:, 1]) * np.sin((coords[:, 0] - lon) / 2) ** 2
        )
        distance = 6371.0088 * 2 * np.arcsin(np.sqrt(np.clip(a, 0, 1)))
        index = int(np.argmin(distance))
        rows.append(
            {
                "station": row.station,
                "candidate": candidates[index]["id"],
                "distance_km": float(distance[index]),
            }
        )
    return pd.DataFrame(rows)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    flow, flow_receipt = fetch(
        "hydrometric-stations", "flow-stations.json", PROV_TERR_STATE_LOC="ON"
    )
    climate, climate_receipt = fetch(
        "climate-stations", "climate-stations.json", PROV_STATE_TERR_CODE="ON"
    )
    # Date-span overlap is necessary, not sufficient: it does not establish
    # precipitation completeness, continuous coverage, or availability timing.
    overlapping_climate = [
        f
        for f in climate
        if f["properties"].get("DLY_FIRST_DATE")
        and f["properties"].get("DLY_LAST_DATE")
        and f["properties"]["DLY_FIRST_DATE"][:10] <= "2025-12-31"
        and f["properties"]["DLY_LAST_DATE"][:10] >= "2010-01-01"
    ]
    features = pd.read_parquet("results/features_primary.parquet")
    training = features[features.year.le(2020)]
    sites = training[["station", "latitude", "longitude"]].drop_duplicates("station")
    finite_sites = sites.dropna(subset=["latitude", "longitude"])
    flow_matches = nearest(finite_sites, flow)
    climate_matches = nearest(finite_sites, overlapping_climate)
    flow_matches.to_csv(OUT / "flow-proximity-only.csv", index=False)
    climate_matches.to_csv(OUT / "climate-proximity-only.csv", index=False)
    # Deterministic pilot, selected without test outcomes.
    counts = (
        training.groupby("station").size().sort_index().sort_values(ascending=False, kind="stable")
    )
    pilot = next(s for s in counts.index if s in set(finite_sites.station))
    flow_id = flow_matches.set_index("station").loc[pilot, "candidate"]
    climate_id = climate_matches.set_index("station").loc[pilot, "candidate"]
    flow_daily, flow_daily_receipt = fetch(
        "hydrometric-daily-mean",
        "pilot-flow-2019.json",
        STATION_NUMBER=flow_id,
        datetime="2019-01-01/2019-12-31",
    )
    climate_daily, climate_daily_receipt = fetch(
        "climate-daily",
        "pilot-climate-2019.json",
        CLIMATE_IDENTIFIER=climate_id,
        datetime="2019-01-01/2019-12-31",
    )
    for rows, date_key, station_key, identifier in [
        (flow_daily, "DATE", "STATION_NUMBER", flow_id),
        (climate_daily, "LOCAL_DATE", "CLIMATE_IDENTIFIER", climate_id),
    ]:
        dates = []
        for feature in rows:
            properties = feature["properties"]
            date = properties[date_key][:10]
            if properties[station_key] != identifier or not date.startswith("2019-"):
                raise ValueError("API returned observations outside the requested station/year")
            dates.append(date)
        if len(dates) != len(set(dates)):
            raise ValueError("Duplicate daily observations require explicit reconciliation")

    def coverage(matches):
        return {
            "within_5_km": int(matches.distance_km.le(5).sum()),
            "within_10_km": int(matches.distance_km.le(10).sum()),
            "within_25_km": int(matches.distance_km.le(25).sum()),
            "median_distance_km": float(matches.distance_km.median()),
        }

    summary = {
        "status": "feasibility audit only; no physical features fitted",
        "selection": "training cohort; pilot maximizes training feature rows, station ID tie-break",
        "eligible_training_stations": len(sites),
        "stations_with_coordinates": len(finite_sites),
        "ontario_flow_inventory": len(flow),
        "ontario_climate_inventory": len(climate),
        "climate_daily_span_overlaps_2010_2025": len(overlapping_climate),
        "flow_proximity_only": coverage(flow_matches),
        "climate_proximity_only": coverage(climate_matches),
        "pilot": {
            "pwqmn_station": pilot,
            "flow_candidate": flow_id,
            "climate_candidate": climate_id,
            "year": 2019,
            "flow_daily_rows": len(flow_daily),
            "nonnull_discharge": sum(
                f["properties"].get("DISCHARGE") is not None for f in flow_daily
            ),
            "climate_daily_rows": len(climate_daily),
            "nonnull_total_precipitation": sum(
                f["properties"].get("TOTAL_PRECIPITATION") is not None for f in climate_daily
            ),
        },
        "limitations": [
            "Flow inventory includes discontinued stations; distance does not prove time coverage.",
            "Nearest geographic gauge need not be connected to the same river or upstream catchment.",
            "Climate span overlap does not prove precipitation completeness at every forecast date.",
            "Daily archive rows do not provide historical publication timestamps.",
            "Same-day daily totals are unavailable before the day ends; prior-day windows are necessary.",
            "A current revised archive cannot establish real-time historical data availability.",
        ],
        "sources": [flow_receipt, climate_receipt, flow_daily_receipt, climate_daily_receipt],
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
