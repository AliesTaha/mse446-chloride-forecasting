"""Unpack included official source snapshots and verify every byte before analysis."""

from pathlib import Path
import gzip
import hashlib
import json
import shutil


def sha256_file(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def acquire_data(root):
    """Work offline from lossless raw CSV archives; never silently change the input."""
    root = Path(root)
    cache = root / "data/cache"
    cache.mkdir(parents=True, exist_ok=True)
    sources = json.loads((root / "data/manifests/sources.json").read_text())
    for source in sources:
        archive = root / source["archive"]
        if sha256_file(archive) != source["archive_sha256"]:
            raise ValueError(f"Damaged archive: {archive.name}")
        destination = cache / source["filename"]
        if not destination.exists():
            partial = destination.with_suffix(".partial")
            try:
                with gzip.open(archive, "rb") as stream, partial.open("wb") as output:
                    shutil.copyfileobj(stream, output)
                if sha256_file(partial) != source["sha256"]:
                    raise ValueError(f"Raw checksum mismatch: {destination.name}")
                partial.replace(destination)
            finally:
                partial.unlink(missing_ok=True)
        if sha256_file(destination) != source["sha256"]:
            raise ValueError(f"Cached raw data changed: {destination.name}")
    return cache, sources
