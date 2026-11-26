"""Fetch the pinned official snapshot and verify it before publishing cached files."""

import hashlib
import json
import os
import tempfile
from datetime import UTC, datetime
from pathlib import Path

import requests

DEFAULT_MANIFEST = Path("docs/receipts/source-manifest.json")


def sha256_file(path: Path) -> str:
    """Hash in bounded memory, including the larger historical CSV files."""
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def ensure_resource(resource: dict, root: Path) -> dict:
    """Reuse only verified cache entries; never replace a good file with an unchecked download."""
    filename = resource["filename"]
    if Path(filename).name != filename or filename in {"", ".", ".."}:
        raise ValueError("Source manifest filenames must be plain basenames")
    destination = root / filename
    if destination.exists():
        if sha256_file(destination) != resource["sha256"]:
            raise ValueError(
                f"Cached source checksum mismatch: {filename}; inspect or replace the cache explicitly"
            )
    else:
        with tempfile.NamedTemporaryFile(
            dir=root, prefix=f".{filename}.", suffix=".partial", delete=False
        ) as temporary:
            partial = Path(temporary.name)
        try:
            with requests.get(resource["url"], stream=True, timeout=120) as response:
                response.raise_for_status()
                with partial.open("wb") as stream:
                    for chunk in response.iter_content(1024 * 1024):
                        stream.write(chunk)
            if sha256_file(partial) != resource["sha256"]:
                raise ValueError(
                    f"Official source changed: {filename}; refusing to use a different snapshot"
                )
            if partial.stat().st_size != resource["bytes"]:
                raise ValueError(f"Source byte count disagrees with manifest: {filename}")
            try:
                # An atomic hard link publishes a complete file without replacing
                # another process's cache entry. Both paths are on the same disk.
                os.link(partial, destination)
            except FileExistsError:
                if sha256_file(destination) != resource["sha256"]:
                    raise ValueError(
                        f"Concurrent cache checksum mismatch: {filename}; "
                        "leaving the existing file untouched"
                    ) from None
        finally:
            partial.unlink(missing_ok=True)
    if destination.stat().st_size != resource["bytes"]:
        raise ValueError(f"Source byte count disagrees with manifest: {filename}")
    return {**resource, "verified_sha256": sha256_file(destination)}


def download(
    root: Path = Path("data/raw"),
    manifest_path: Path = DEFAULT_MANIFEST,
    receipt_path: Path = Path("results/source-manifest.json"),
) -> None:
    """Reproduce from the committed manifest without querying a mutable catalogue.

    A new source snapshot requires a deliberately reviewed new manifest. This
    command must not silently redefine the scientific input while reproducing it.
    """
    manifest = json.loads(manifest_path.read_text())
    root.mkdir(parents=True, exist_ok=True)
    receipts = []
    filenames = [item["filename"] for item in manifest["resources"]]
    if len(set(filenames)) != len(filenames):
        raise ValueError("Duplicate filenames in source manifest")
    for resource in manifest["resources"]:
        receipts.append(ensure_resource(resource, root))
        print(f"Verified: {resource['filename']}", flush=True)
    receipt = {
        "recorded_utc": datetime.now(UTC).isoformat(),
        "catalog": manifest["catalog"],
        "pinned_manifest_sha256": sha256_file(manifest_path),
        "resources": receipts,
    }
    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    receipt_path.write_text(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    download()
