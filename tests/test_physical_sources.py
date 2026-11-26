"""Audit source identity and distance semantics without network access."""

import gzip
import hashlib
import importlib.util
import json
from pathlib import Path

import pandas as pd
import pytest

spec = importlib.util.spec_from_file_location(
    "physical_audit", Path(__file__).resolve().parents[1] / "scripts/audit_physical_sources.py"
)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def test_snapshot_requires_exact_response_and_request(tmp_path):
    content = json.dumps({"features": [{"id": "station"}], "links": []}).encode()
    path = tmp_path / "stations.json.gz"
    path.write_bytes(gzip.compress(content, mtime=0))
    source = {
        "url": "https://api.weather.gc.ca/collections/hydrometric-stations/items?f=json&limit=10000&PROV_TERR_STATE_LOC=ON",
        "sha256": hashlib.sha256(content).hexdigest(),
        "records": 1,
    }
    params = {"PROV_TERR_STATE_LOC": "ON"}
    rows, receipt = audit.replay_snapshot(
        tmp_path, "stations.json", "hydrometric-stations", params, source
    )
    assert rows == [{"id": "station"}] and receipt == source
    with pytest.raises(ValueError, match="query does not match"):
        audit.replay_snapshot(
            tmp_path, "stations.json", "hydrometric-stations", {"PROV_TERR_STATE_LOC": "BC"}, source
        )
    path.write_bytes(gzip.compress(content + b" ", mtime=0))
    with pytest.raises(ValueError, match="checksum mismatch"):
        audit.replay_snapshot(tmp_path, "stations.json", "hydrometric-stations", params, source)


def test_snapshot_rejects_pagination_and_wrong_record_count(tmp_path):
    data = {"features": [], "links": [{"rel": "next", "href": "next-page"}]}
    content = json.dumps(data).encode()
    path = tmp_path / "stations.json.gz"
    path.write_bytes(gzip.compress(content))
    source = {
        "url": "https://api.weather.gc.ca/collections/climate-stations/items?f=json&limit=10000",
        "sha256": hashlib.sha256(content).hexdigest(),
        "records": 0,
    }
    with pytest.raises(ValueError, match="paginated"):
        audit.replay_snapshot(tmp_path, "stations.json", "climate-stations", {}, source)
    data["links"] = []
    content = json.dumps(data).encode()
    path.write_bytes(gzip.compress(content))
    source.update(sha256=hashlib.sha256(content).hexdigest(), records=1)
    with pytest.raises(ValueError, match="record count"):
        audit.replay_snapshot(tmp_path, "stations.json", "climate-stations", {}, source)


def test_nearest_uses_geographic_coordinates_and_reports_distance():
    sites = pd.DataFrame({"station": ["origin"], "latitude": [0.0], "longitude": [0.0]})
    candidates = [
        {"id": "far", "geometry": {"coordinates": [0.0, 2.0]}},
        {"id": "near", "geometry": {"coordinates": [1.0, 0.0]}},
    ]
    match = audit.nearest(sites, candidates).iloc[0]
    assert match.candidate == "near"
    assert match.distance_km == pytest.approx(111.19508, abs=0.00001)
    with pytest.raises(ValueError, match="No candidate"):
        audit.nearest(sites, [])
