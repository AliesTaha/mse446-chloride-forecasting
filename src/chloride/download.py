"""Download official inputs with immutable SHA-256 receipts; never commit raw data."""

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import requests

CATALOG = "https://data.ontario.ca/api/3/action/package_show?id=provincial-stream-water-quality-monitoring-network"
RESOURCES = (
    "Data 2010 - 2018",
    "Data 2019 - March 2021",
    "Data March 2021 - 2024",
    "Data 2025",
    "Coordinates",
    "Remark Value Qualifiers",
    "Parameter Lookup",
)


def download(root=Path("data/raw")):
    root.mkdir(parents=True, exist_ok=True)
    response = requests.get(CATALOG, timeout=60)
    response.raise_for_status()
    catalog = response.json()
    (root / "catalog.json").write_text(json.dumps(catalog, indent=2))
    receipts = []
    for name in RESOURCES:
        matches = [r for r in catalog["result"]["resources"] if r["name"] == name]
        if len(matches) != 1:
            raise ValueError(f"Expected one catalogue resource: {name}")
        resource = matches[0]
        path = root / resource["url"].split("/")[-1]
        if not path.exists():
            partial = path.with_suffix(path.suffix + ".partial")
            with requests.get(resource["url"], stream=True, timeout=120) as response:
                response.raise_for_status()
                with partial.open("wb") as out:
                    for chunk in response.iter_content(1024 * 1024):
                        out.write(chunk)
            partial.rename(path)
        receipts.append(
            {
                "name": name,
                "url": resource["url"],
                "filename": path.name,
                "bytes": path.stat().st_size,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
        )
        print(f"Available: {path.name}", flush=True)
    expected_path = Path("docs/receipts/source-manifest.json")
    if expected_path.exists():
        expected = {
            r["filename"]: r["sha256"] for r in json.loads(expected_path.read_text())["resources"]
        }
        for receipt in receipts:
            if receipt["sha256"] != expected.get(receipt["filename"]):
                raise ValueError(
                    f"Source changed: {receipt['filename']}. Do not silently reproduce with different data."
                )
    manifest = {
        "recorded_utc": datetime.now(UTC).isoformat(),
        "catalog": CATALOG,
        "resources": receipts,
    }
    Path("results").mkdir(exist_ok=True)
    Path("results/source-manifest.json").write_text(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    download()
