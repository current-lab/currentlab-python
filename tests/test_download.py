from __future__ import annotations

from pathlib import Path

import pytest
import requests

from currentlab import _download
from currentlab._exceptions import CurrentLabDownloadError


def test_stream_to_file_writes_all_chunks(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb) -> bool:
            return False

        def raise_for_status(self) -> None:
            return None

        def iter_content(self, chunk_size: int):
            assert chunk_size == _download._CHUNK_SIZE
            yield b"abc"
            yield b"123"

    monkeypatch.setattr(
        _download.requests, "get", lambda *args, **kwargs: FakeResponse()
    )

    dest = tmp_path / "file.nc"
    _download._stream_to_file("https://example.com/file.nc", dest)

    assert dest.read_bytes() == b"abc123"


def test_stream_to_file_wraps_request_errors(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def raise_timeout(*args, **kwargs):
        raise requests.Timeout("too slow")

    monkeypatch.setattr(_download.requests, "get", raise_timeout)

    with pytest.raises(CurrentLabDownloadError, match="Download failed"):
        _download._stream_to_file("https://example.com/file.nc", tmp_path / "file.nc")


def test_download_to_path_creates_parent_directory(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls: list[tuple[str, Path]] = []
    monkeypatch.setattr(
        _download,
        "_stream_to_file",
        lambda url, dest: calls.append((url, dest)),
    )

    dest = tmp_path / "nested" / "data.nc"
    result = _download.download_to_path("https://example.com/data.nc", dest)

    assert result == dest
    assert dest.parent.exists()
    assert calls == [("https://example.com/data.nc", dest)]


def test_temp_download_removes_temp_file_after_use(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_stream(url: str, dest: Path) -> None:
        dest.write_bytes(b"data")

    monkeypatch.setattr(_download, "_stream_to_file", fake_stream)

    captured_path: Path | None = None
    with _download.temp_download("https://example.com/data.nc") as tmp_path:
        captured_path = tmp_path
        assert tmp_path.exists()
        assert tmp_path.read_bytes() == b"data"

    assert captured_path is not None
    assert not captured_path.exists()


def test_temp_download_cleans_up_even_when_consumer_raises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        _download, "_stream_to_file", lambda url, dest: dest.write_text("ok")
    )

    captured_path: Path | None = None
    with pytest.raises(RuntimeError, match="boom"):
        with _download.temp_download("https://example.com/data.nc") as tmp_path:
            captured_path = tmp_path
            raise RuntimeError("boom")

    assert captured_path is not None
    assert not captured_path.exists()
