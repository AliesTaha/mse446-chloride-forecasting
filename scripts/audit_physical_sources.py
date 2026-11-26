"""Inventory physical-driver sources; proximity is not a valid hydrologic join.

This audit does not modify model features or select models. Raw API responses
are retained locally with hashes; compact findings are suitable for a receipt.
"""

import argparse
import gzip
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import numpy as np
import pandas as pd
import requests

from chloride.download import sha256_file
from chloride.provenance import code_provenance
from chloride.verify import compare_values

BASE = "https://api.weather.gc.ca/collections"
OUT = Path("results/physical-source-audit")


def fetch(collection, filename, *, output=OUT, snapshot_dir=None, source=None, **params):
    """Save the exact response, refusing silently truncated inventories."""
    if snapshot_dir is not None:
        return replay_snapshot(snapshot_dir, filename, collection, params, source)
    response = requests.get(
        f"{BASE}/{collection}/items", params={"f": "json", "limit": 10000, **params}, timeout=60
    )
    response.raise_for_status()
    data = response.json()
    if any(link.get("rel") == "next" for link in data.get("links", [])):
        raise ValueError("Response paginated; narrow the audit query before using it")
    (output / filename).write_bytes(response.content)
    receipt = {
        "url": response.url,
        "retrieved_utc": datetime.now(UTC).isoformat(),
        "sha256": hashlib.sha256(response.content).hexdigest(),
        "records": len(data["features"]),
        "local_file": str(output / filename),
    }
    return data["features"], receipt


def replay_snapshot(directory, filename, collection, params, source):
    """Replay the recorded response only when its bytes and query match the receipt."""
    if source is None:
        raise ValueError(f"No recorded source for {filename}")
    url = urlsplit(source["url"])
    expected_query = {
        key: [str(value)] for key, value in {"f": "json", "limit": 10000, **params}.items()
    }
    if (
        url.scheme != "https"
        or url.netloc != "api.weather.gc.ca"
        or url.path != f"/collections/{collection}/items"
        or parse_qs(url.query) != expected_query
    ):
        raise ValueError(f"Snapshot query does not match requested audit: {filename}")
    content = gzip.decompress((directory / (filename + ".gz")).read_bytes())
    if hashlib.sha256(content).hexdigest() != source["sha256"]:
        raise ValueError(f"Snapshot checksum mismatch: {filename}")
    data = json.loads(content)
    if any(link.get("rel") == "next" for link in data.get("links", [])):
        raise ValueError("Snapshot is paginated; cannot treat it as complete")
    if len(data["features"]) != source["records"]:
        raise ValueError(f"Snapshot record count differs from source receipt: {filename}")
    return data["features"], source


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


def main(
    output=OUT, snapshot_dir=None, reference=Path("docs/receipts/physical-source-summary.json")
):
    output.mkdir(parents=True, exist_ok=True)
    expected = json.loads(reference.read_text()) if snapshot_dir is not None else None
    sources = (
        {Path(source["local_file"]).name: source for source in expected["sources"]}
        if expected is not None
        else {}
    )

    def acquire(collection, filename, **params):
        return fetch(
            collection,
            filename,
            output=output,
            snapshot_dir=snapshot_dir,
            source=sources.get(filename),
            **params,
        )

    flow, flow_receipt = acquire(
        "hydrometric-stations", "flow-stations.json", PROV_TERR_STATE_LOC="ON"
    )
    climate, climate_receipt = acquire(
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
    feature_path = Path("results/features_primary.parquet")
    if snapshot_dir is not None:
        frozen = json.loads(Path("docs/receipts/frozen-config.json").read_text())
        if sha256_file(feature_path) != frozen["primary_feature_sha256"]:
            raise ValueError("Snapshot replay requires the original primary feature table")
    features = pd.read_parquet(feature_path)
    training = features[features.year.le(2020)]
    sites = training[["station", "latitude", "longitude"]].drop_duplicates("station")
    finite_sites = sites.dropna(subset=["latitude", "longitude"])
    flow_matches = nearest(finite_sites, flow)
    climate_matches = nearest(finite_sites, overlapping_climate)
    flow_matches.to_csv(output / "flow-proximity-only.csv", index=False)
    climate_matches.to_csv(output / "climate-proximity-only.csv", index=False)
    # Deterministic pilot, selected without test outcomes.
    counts = (
        training.groupby("station").size().sort_index().sort_values(ascending=False, kind="stable")
    )
    pilot = next(s for s in counts.index if s in set(finite_sites.station))
    flow_id = flow_matches.set_index("station").loc[pilot, "candidate"]
    climate_id = climate_matches.set_index("station").loc[pilot, "candidate"]
    flow_daily, flow_daily_receipt = acquire(
        "hydrometric-daily-mean",
        "pilot-flow-2019.json",
        STATION_NUMBER=flow_id,
        datetime="2019-01-01/2019-12-31",
    )
    climate_daily, climate_daily_receipt = acquire(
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
    if expected is not None:
        differences = compare_values(summary, expected)
        if differences:
            raise ValueError("Physical snapshot replay differs:\n" + "\n".join(differences))
    summary["provenance"] = {
        **code_provenance(),
        "audit_code_sha256": sha256_file(Path(__file__)),
        "mode": "verified snapshot replay" if snapshot_dir is not None else "live API query",
        "feature_sha256": sha256_file(Path("results/features_primary.parquet")),
        "reference_sha256": sha256_file(reference) if expected is not None else None,
        "proximity_sha256": {
            name: sha256_file(output / name)
            for name in ["flow-proximity-only.csv", "climate-proximity-only.csv"]
        },
    }
    (output / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--snapshot-dir", type=Path, help="Replay pinned compressed responses offline"
    )
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args()
    main(output=args.output, snapshot_dir=args.snapshot_dir)
