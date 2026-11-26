"""Acquire a fixed exploratory weather pilot and build strictly past-day windows.

Selection uses only pre-2016 PWQMN coverage and pinned catalogue metadata.
This module does not fit models or read forecast errors.
"""

import argparse
import gzip
import hashlib
import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from chloride.download import sha256_file
from chloride.provenance import code_provenance

START = date(2009, 12, 24)
END = date(2020, 12, 31)
WEATHER_FEATURES = ["precipitation_sum_7d", "temperature_mean_7d"]
API = "https://api.weather.gc.ca/collections/climate-daily/items"


def select_pilot(features, inventory):
    """Fix the first twenty eligible sites before examining weather coverage."""
    training = features.loc[features.year.between(2010, 2015)]
    counts = training.groupby("station").size()
    locations = training[["station", "latitude", "longitude"]].drop_duplicates()
    unique = ~locations.station.duplicated(keep=False)
    finite = np.isfinite(locations[["latitude", "longitude"]]).all(axis=1)
    locations = locations.loc[unique & finite].set_index("station")
    ranked = counts.rename("training_rows").reset_index()
    ranked = ranked.loc[ranked.training_rows.ge(24) & ranked.station.isin(locations.index)]
    ranked = ranked.sort_values(["training_rows", "station"], ascending=[False, True]).head(20)
    candidates = sorted(
        [
            item
            for item in inventory
            if item["properties"].get("DLY_FIRST_DATE")
            and item["properties"].get("DLY_LAST_DATE")
            and item["properties"]["DLY_FIRST_DATE"][:10] <= "2010-01-01"
            and item["properties"]["DLY_LAST_DATE"][:10] >= "2015-12-31"
        ],
        key=lambda item: item["id"],
    )
    if not candidates:
        raise ValueError("No climate catalogue candidates cover the fixed training span")
    if len({item["id"] for item in candidates}) != len(candidates):
        raise ValueError("Climate catalogue identifiers must be unique")
    coordinates = np.array([item["geometry"]["coordinates"] for item in candidates], dtype=float)
    if coordinates.shape != (len(candidates), 2) or not np.isfinite(coordinates).all():
        raise ValueError("Climate candidates require finite point coordinates")
    coordinates = np.radians(coordinates)
    selected = []
    for row in ranked.itertuples():
        latitude, longitude = locations.loc[row.station, ["latitude", "longitude"]]
        lat, lon = np.radians([latitude, longitude])
        a = (
            np.sin((coordinates[:, 1] - lat) / 2) ** 2
            + np.cos(lat) * np.cos(coordinates[:, 1]) * np.sin((coordinates[:, 0] - lon) / 2) ** 2
        )
        distances = 6371.0088 * 2 * np.arcsin(np.sqrt(np.clip(a, 0, 1)))
        nearest = int(np.argmin(distances))  # sorted IDs resolve exact distance ties
        selected.append(
            {
                "station": row.station,
                "training_rows": int(row.training_rows),
                "latitude": float(latitude),
                "longitude": float(longitude),
                "climate_id": candidates[nearest]["id"],
                "distance_km": float(distances[nearest]),
                "within_25_km": bool(distances[nearest] <= 25),
            }
        )
    return selected


def decode_daily(content, climate_id):
    """Validate response scope and preserve rejected/missing values as missing."""
    data = json.loads(content)
    if any(link.get("rel") == "next" for link in data.get("links", [])):
        raise ValueError("Weather response is paginated; incomplete series cannot be used")
    rows = []
    seen = set()
    for feature in data["features"]:
        props = feature["properties"]
        day = date.fromisoformat(props["LOCAL_DATE"][:10])
        if props["CLIMATE_IDENTIFIER"] != climate_id or not START <= day <= END:
            raise ValueError("Weather observation outside requested station/date scope")
        if day in seen:
            raise ValueError("Duplicate weather station/date requires explicit reconciliation")
        seen.add(day)
        accepted = []
        for name in ("TOTAL_PRECIPITATION", "MEAN_TEMPERATURE"):
            value = props.get(name)
            flag = props.get(name + "_FLAG")
            valid = (
                value is not None
                and not isinstance(value, bool)
                and isinstance(value, (int, float))
                and np.isfinite(value)
                and flag in (None, "")
                and (name != "TOTAL_PRECIPITATION" or value >= 0)
            )
            accepted.append(float(value) if valid else np.nan)
        rows.append(
            {
                "climate_id": climate_id,
                "date": pd.Timestamp(day),
                "precipitation": accepted[0],
                "temperature": accepted[1],
            }
        )
    return pd.DataFrame(rows, columns=["climate_id", "date", "precipitation", "temperature"])


def add_weather_windows(features, selection, daily):
    """Require all seven dates d-8..d-2; missing days never become dry days."""
    matches = {row["station"]: row["climate_id"] for row in selection if row["within_25_km"]}
    if daily.duplicated(["climate_id", "date"]).any():
        raise ValueError("Duplicate daily input cannot define a weather window")
    lookup = {
        (row.climate_id, row.date.date()): (row.precipitation, row.temperature)
        for row in daily.itertuples()
    }
    cohort = features.loc[features.station.isin(matches) & features.year.between(2010, 2020)].copy()
    summaries = []
    for row in cohort.itertuples():
        days = [row.date.date() - timedelta(days=offset) for offset in range(8, 1, -1)]
        values = np.array(
            [lookup.get((matches[row.station], day), (np.nan, np.nan)) for day in days]
        )
        complete = bool(np.isfinite(values).all())
        summaries.append(
            (
                values[:, 0].sum() if complete else np.nan,
                values[:, 1].mean() if complete else np.nan,
                complete,
            )
        )
    for index, name in enumerate([*WEATHER_FEATURES, "weather_complete"]):
        cohort[name] = [row[index] for row in summaries]
    cohort["climate_id"] = cohort.station.map(matches)
    return cohort


def pinned_inputs():
    feature_path = Path("results/features_primary.parquet")
    frozen = json.loads(Path("docs/receipts/frozen-config.json").read_text())
    if sha256_file(feature_path) != frozen["primary_feature_sha256"]:
        raise ValueError("Weather pilot requires the original primary feature snapshot")
    physical = json.loads(Path("docs/receipts/physical-source-summary.json").read_text())
    source = next(
        row for row in physical["sources"] if row["local_file"].endswith("climate-stations.json")
    )
    content = gzip.decompress(
        Path("docs/source-snapshots/physical/climate-stations.json.gz").read_bytes()
    )
    if hashlib.sha256(content).hexdigest() != source["sha256"]:
        raise ValueError("Pinned climate station inventory hash mismatch")
    return pd.read_parquet(feature_path), json.loads(content)["features"], source["sha256"]


def acquire(output=Path("data/raw/weather")):
    """Acquire once, preserving exact bytes and a receipt for every completed query."""
    features, inventory, inventory_hash = pinned_inputs()
    selection = select_pilot(features, inventory)
    output.mkdir(parents=True, exist_ok=True)
    sources = []
    for climate_id in sorted({row["climate_id"] for row in selection if row["within_25_km"]}):
        if not climate_id.isalnum():
            raise ValueError("Climate IDs must be alphanumeric basenames")
        target = output / f"{climate_id}.json.gz"
        receipt_path = output / f"{climate_id}.receipt.json"
        params = {
            "f": "json",
            "limit": 10000,
            "CLIMATE_IDENTIFIER": climate_id,
            "datetime": f"{START}/{END}",
        }
        url = requests.Request("GET", API, params=params).prepare().url
        if target.exists() and receipt_path.exists():
            source = json.loads(receipt_path.read_text())
            content = gzip.decompress(target.read_bytes())
            if source["url"] != url or hashlib.sha256(content).hexdigest() != source["sha256"]:
                raise ValueError("Cached weather source query/checksum mismatch")
        elif target.exists() or receipt_path.exists():
            raise ValueError("Incomplete weather cache entry requires explicit inspection")
        else:
            response = requests.get(url, timeout=120)
            response.raise_for_status()
            content = response.content
            decode_daily(content, climate_id)
            source = {
                "climate_id": climate_id,
                "url": url,
                "retrieved_utc": datetime.now(UTC).isoformat(),
                "sha256": hashlib.sha256(content).hexdigest(),
                "file": target.name,
                "bytes": len(content),
            }
            target.write_bytes(gzip.compress(content, mtime=0))
            receipt_path.write_text(json.dumps(source, indent=2) + "\n")
        daily = decode_daily(content, climate_id)
        sources.append(
            source
            | {
                "rows": len(daily),
                "accepted_precipitation": int(daily.precipitation.notna().sum()),
                "accepted_temperature": int(daily.temperature.notna().sum()),
            }
        )
        print(f"Verified weather {climate_id}: {len(daily)} daily records", flush=True)
    receipt = {
        "status": "acquired; no weather models fitted",
        "selection": selection,
        "sources": sources,
        "inventory_sha256": inventory_hash,
        "feature_sha256": sha256_file(Path("results/features_primary.parquet")),
        "protocol_sha256": sha256_file(Path("docs/weather-extension-protocol.md")),
        "provenance": code_provenance(),
    }
    Path("results/weather").mkdir(parents=True, exist_ok=True)
    Path("results/weather/acquisition.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("data/raw/weather"))
    args = parser.parse_args()
    acquire(args.output)
