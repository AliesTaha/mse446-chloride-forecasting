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
    assert list(tmp_path.iterdir()) == []
    monkeypatch.setattr(
        "chloride.download.requests.get", lambda *a, **k: Response(b"official-data")
    )
    ensure_resource(resource(), tmp_path)
    assert (tmp_path / "fixture.csv").read_bytes() == b"official-data"


def test_wrong_manifest_size_never_publishes_download(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "chloride.download.requests.get", lambda *a, **k: Response(b"official-data")
    )
    manifest = {**resource(), "bytes": 999}
    with pytest.raises(ValueError, match="byte count"):
        ensure_resource(manifest, tmp_path)
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("concurrent_content", [b"official-data", b"different"])
def test_concurrent_cache_publication_is_never_overwritten(
    tmp_path, monkeypatch, concurrent_content
):
    import os

    link = os.link

    def competing_writer(source, destination):
        destination.write_bytes(concurrent_content)
        link(source, destination)

    monkeypatch.setattr("chloride.download.os.link", competing_writer)
    monkeypatch.setattr(
        "chloride.download.requests.get", lambda *a, **k: Response(b"official-data")
    )
    if concurrent_content == b"official-data":
        ensure_resource(resource(), tmp_path)
    else:
        with pytest.raises(ValueError, match="Concurrent cache checksum"):
            ensure_resource(resource(), tmp_path)
    assert (tmp_path / "fixture.csv").read_bytes() == concurrent_content
    assert [p.name for p in tmp_path.iterdir()] == ["fixture.csv"]


def test_interrupted_download_cleans_only_its_own_temporary_file(tmp_path, monkeypatch):
    other_partial = tmp_path / ".fixture.csv.other.partial"
    other_partial.write_bytes(b"another process")

    class InterruptedResponse(Response):
        def iter_content(self, size):
            yield b"partial data"
            raise ConnectionError("connection interrupted")

    monkeypatch.setattr("chloride.download.requests.get", lambda *a, **k: InterruptedResponse(b""))
    with pytest.raises(ConnectionError, match="interrupted"):
        ensure_resource(resource(), tmp_path)
    assert list(tmp_path.iterdir()) == [other_partial]
    assert other_partial.read_bytes() == b"another process"


def test_two_downloads_can_complete_concurrently(tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    readers = Barrier(2)

    class SynchronizedResponse(Response):
        def iter_content(self, size):
            # Both calls have opened their temporary file before either finishes.
            readers.wait(timeout=5)
            yield self.content

    monkeypatch.setattr(
        "chloride.download.requests.get", lambda *a, **k: SynchronizedResponse(b"official-data")
    )
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(ensure_resource, resource(), tmp_path) for _ in range(2)]
        results = [future.result(timeout=10) for future in futures]
    assert all(result["verified_sha256"] == resource()["sha256"] for result in results)
    assert (tmp_path / "fixture.csv").read_bytes() == b"official-data"
    assert [p.name for p in tmp_path.iterdir()] == ["fixture.csv"]
