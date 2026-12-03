from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

import pytest

from currentlab import _client


def _response(*names: str) -> dict:
    return {
        "meta": {},
        "files": [
            {"sequence_id": i, "url": f"https://example.com/{n}", "file_name": n}
            for i, n in enumerate(names)
        ],
    }


def test_coerce_run_date_accepts_string() -> None:
    assert _client._coerce_run_date("latest") == "latest"


def test_coerce_run_date_accepts_date() -> None:
    assert _client._coerce_run_date(date(2025, 3, 1)) == "2025-03-01"


def test_coerce_run_date_accepts_datetime() -> None:
    assert _client._coerce_run_date(datetime(2025, 3, 1, 14, 30, 0)) == "2025-03-01"


def test_load_dataset_rejects_save_dir_and_save_path() -> None:
    with pytest.raises(
        ValueError, match="Provide either save_dir or save_path, not both"
    ):
        _client.load_dataset(
            region="oahu",
            product="wave",
            save_dir="./data",
            save_path="./data/file.nc",
        )


def test_existing_save_path_skips_api_and_download(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    existing = tmp_path / "existing.nc"
    existing.touch()

    def fail(**_):
        raise AssertionError("API should not be called")

    monkeypatch.setattr(_client, "request_gridded_files", fail)
    monkeypatch.setattr(_client, "download_to_path", fail)
    open_calls: list = []
    monkeypatch.setattr(
        _client.xr,
        "open_dataset",
        lambda path, engine: open_calls.append((path, engine)) or "ds",
    )

    assert (
        _client.load_dataset(region="oahu", product="wave", save_path=existing) == "ds"
    )
    assert open_calls == [(existing, "netcdf4")]


def test_downloads_to_save_path(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    dest = tmp_path / "mine.nc"
    monkeypatch.setattr(
        _client, "request_gridded_files", lambda **_: _response("remote.nc")
    )
    download_calls: list = []
    monkeypatch.setattr(
        _client, "download_to_path", lambda url, d: download_calls.append((url, d))
    )
    monkeypatch.setattr(_client.xr, "open_dataset", lambda path, engine: "ds")

    assert _client.load_dataset(region="oahu", product="wave", save_path=dest) == "ds"
    assert download_calls == [("https://example.com/remote.nc", dest)]


def test_downloads_to_save_dir(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(
        _client, "request_gridded_files", lambda **_: _response("oahu-wave-20260309.nc")
    )
    download_calls: list = []
    monkeypatch.setattr(
        _client, "download_to_path", lambda url, d: download_calls.append((url, d))
    )
    monkeypatch.setattr(_client.xr, "open_dataset", lambda path, engine: "ds")

    assert (
        _client.load_dataset(region="oahu", product="wave", save_dir=tmp_path) == "ds"
    )
    assert download_calls == [
        (
            "https://example.com/oahu-wave-20260309.nc",
            tmp_path / "oahu-wave-20260309.nc",
        )
    ]


def test_save_dir_reuses_existing_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / "cached.nc").touch()
    monkeypatch.setattr(
        _client, "request_gridded_files", lambda **_: _response("cached.nc")
    )

    def fail(*_):
        raise AssertionError("should not download")

    monkeypatch.setattr(_client, "download_to_path", fail)
    monkeypatch.setattr(_client.xr, "open_dataset", lambda path, engine: "ds")

    assert (
        _client.load_dataset(region="oahu", product="wave", save_dir=tmp_path) == "ds"
    )


def test_uses_first_file_in_sequence(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    response = _response("a.nc", "b.nc")
    response["files"].reverse()
    monkeypatch.setattr(_client, "request_gridded_files", lambda **_: response)
    download_calls: list = []
    monkeypatch.setattr(
        _client, "download_to_path", lambda url, d: download_calls.append((url, d))
    )
    monkeypatch.setattr(_client.xr, "open_dataset", lambda path, engine: "ds")

    _client.load_dataset(region="oahu", product="wave", save_dir=tmp_path)
    assert download_calls[0][0] == "https://example.com/a.nc"


def test_temp_mode_loads_into_memory(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(
        _client, "request_gridded_files", lambda **_: _response("remote.nc")
    )

    class TempDownloadContext:
        def __enter__(self) -> Path:
            return tmp_path / "temp.nc"

        def __exit__(self, *exc) -> bool:
            return False

    monkeypatch.setattr(_client, "temp_download", lambda _: TempDownloadContext())

    class FakeDataset:
        def __enter__(self):
            return self

        def __exit__(self, *exc) -> bool:
            return False

        def load(self) -> str:
            return "loaded"

    open_calls: list = []
    monkeypatch.setattr(
        _client.xr,
        "open_dataset",
        lambda path, engine: open_calls.append((path, engine)) or FakeDataset(),
    )

    assert _client.load_dataset(region="oahu", product="wave") == "loaded"
    assert open_calls == [(tmp_path / "temp.nc", "netcdf4")]


def test_passes_request_parameters(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    recorded: list[dict] = []

    def fake_request(**kwargs):
        recorded.append(kwargs)
        return _response("remote.nc")

    monkeypatch.setattr(_client, "request_gridded_files", fake_request)
    monkeypatch.setattr(_client.xr, "open_dataset", lambda path, engine: "ds")
    monkeypatch.setattr(_client, "download_to_path", lambda *_: None)

    _client.load_dataset(
        region="oahu",
        product="wave",
        source="highres",
        save_dir=tmp_path,
        run_date=datetime(2025, 3, 1, 23, 59, 59),
    )

    assert recorded[0]["product"] == "wave"
    assert recorded[0]["source"] == "highres"
    assert recorded[0]["file_format"] == "netcdf"
    assert recorded[0]["run_date"] == "2025-03-01"


def test_run_date_defaults_to_latest(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    recorded: list[dict] = []

    def fake_request(**kwargs):
        recorded.append(kwargs)
        return _response("remote.nc")

    monkeypatch.setattr(_client, "request_gridded_files", fake_request)
    monkeypatch.setattr(_client.xr, "open_dataset", lambda path, engine: "ds")
    monkeypatch.setattr(_client, "download_to_path", lambda *_: None)

    _client.load_dataset(region="oahu", product="wave", save_dir=tmp_path)
    assert recorded[0]["run_date"] == "latest"
