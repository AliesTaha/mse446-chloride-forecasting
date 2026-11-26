import hashlib

import pytest

from chloride.download import ensure_resource


def resource(content=b"official-data"):
    return {
        "filename": "fixture.csv",
        "url": "https://example.invalid/fixture.csv",
        "bytes": len(content),
        "sha256": hashlib.sha256(content).hexdigest(),
    }


class Response:
    def __init__(self, content):
        self.content = content

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def raise_for_status(self):
        pass

    def iter_content(self, size):
        yield self.content


def test_verified_cache_requires_no_network(tmp_path, monkeypatch):
    (tmp_path / "fixture.csv").write_bytes(b"official-data")

    def unexpected(*args, **kwargs):
        raise AssertionError("Network should not be used")

    monkeypatch.setattr("chloride.download.requests.get", unexpected)
    assert ensure_resource(resource(), tmp_path)["verified_sha256"] == resource()["sha256"]


def test_bad_cached_file_is_not_silently_overwritten(tmp_path):
    (tmp_path / "fixture.csv").write_bytes(b"changed")
    with pytest.raises(ValueError, match="Cached source checksum"):
        ensure_resource(resource(), tmp_path)
    assert (tmp_path / "fixture.csv").read_bytes() == b"changed"


def test_new_download_is_verified_before_publishing(tmp_path, monkeypatch):
    monkeypatch.setattr("chloride.download.requests.get", lambda *a, **k: Response(b"wrong"))
    with pytest.raises(ValueError, match="Official source changed"):
        ensure_resource(resource(), tmp_path)
    assert not (tmp_path / "fixture.csv").exists()
    assert not (tmp_path / "fixture.csv.partial").exists()
    monkeypatch.setattr(
        "chloride.download.requests.get", lambda *a, **k: Response(b"official-data")
    )
    ensure_resource(resource(), tmp_path)
    assert (tmp_path / "fixture.csv").read_bytes() == b"official-data"
