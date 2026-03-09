from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

import pytest

from currentlab import _client


def test_coerce_run_date_accepts_string() -> None:
    assert _client._coerce_run_date("latest") == "latest"


def test_coerce_run_date_accepts_date() -> None:
    assert _client._coerce_run_date(date(2025, 3, 1)) == "2025-03-01"


def test_coerce_run_date_accepts_datetime() -> None:
    value = datetime(2025, 3, 1, 14, 30, 0)
    assert _client._coerce_run_date(value) == "2025-03-01"


def test_load_dataset_rejects_save_dir_and_save_path() -> None:
    with pytest.raises(ValueError, match="Provide either save_dir or save_path, not both"):
        _client.load_dataset(
            region="oahu",
            dataset_type="waves",
            save_dir="./data",
            save_path="./data/file.nc",
        )


def test_load_dataset_uses_existing_save_path(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    existing = tmp_path / "existing.nc"
    existing.touch()

    monkeypatch.setattr(
        _client,
        "request_gridded_file",
        lambda **_: {"download_url": "https://example.com/file.nc", "file_name": "remote.nc"},
    )
    download_calls: list[tuple[str, Path]] = []
    monkeypatch.setattr(
        _client,
        "download_to_path",
        lambda url, dest: download_calls.append((url, dest)),
    )

    open_calls: list[tuple[Path, str]] = []

    def fake_open_dataset(path: Path, engine: str):
        open_calls.append((path, engine))
        return "dataset"

    monkeypatch.setattr(_client.xr, "open_dataset", fake_open_dataset)

    result = _client.load_dataset(region="oahu", dataset_type="waves", save_path=existing)

    assert result == "dataset"
    assert download_calls == []
    assert open_calls == [(existing, "netcdf4")]


def test_load_dataset_downloads_to_save_dir(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(
        _client,
        "request_gridded_file",
        lambda **_: {
            "download_url": "https://example.com/file.nc",
            "file_name": "oahu_waves_latest.nc",
        },
    )

    download_calls: list[tuple[str, Path]] = []
    monkeypatch.setattr(
        _client,
        "download_to_path",
        lambda url, dest: download_calls.append((url, dest)),
    )
    monkeypatch.setattr(_client.xr, "open_dataset", lambda path, engine: "dataset")

    result = _client.load_dataset(region="oahu", dataset_type="waves", save_dir=tmp_path)

    expected_dest = tmp_path / "oahu_waves_latest.nc"
    assert result == "dataset"
    assert download_calls == [("https://example.com/file.nc", expected_dest)]


def test_load_dataset_temp_mode_loads_into_memory(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(
        _client,
        "request_gridded_file",
        lambda **_: {"download_url": "https://example.com/file.nc", "file_name": "remote.nc"},
    )

    class TempDownloadContext:
        def __enter__(self) -> Path:
            return tmp_path / "temp.nc"

        def __exit__(self, exc_type, exc, tb) -> bool:
            return False

    monkeypatch.setattr(_client, "temp_download", lambda _: TempDownloadContext())

    open_calls: list[tuple[Path, str]] = []

    class FakeDatasetContext:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb) -> bool:
            return False

        def load(self) -> str:
            return "loaded-dataset"

    def fake_open_dataset(path: Path, engine: str):
        open_calls.append((path, engine))
        return FakeDatasetContext()

    monkeypatch.setattr(_client.xr, "open_dataset", fake_open_dataset)

    result = _client.load_dataset(region="oahu", dataset_type="waves")

    assert result == "loaded-dataset"
    assert open_calls == [(tmp_path / "temp.nc", "netcdf4")]


def test_load_dataset_coerces_datetime_before_api_call(monkeypatch: pytest.MonkeyPatch) -> None:
    recorded_run_dates: list[str] = []

    def fake_request_gridded_file(**kwargs):
        recorded_run_dates.append(kwargs["run_date"])
        return {"download_url": "https://example.com/file.nc", "file_name": "remote.nc"}

    monkeypatch.setattr(_client, "request_gridded_file", fake_request_gridded_file)
    monkeypatch.setattr(_client.xr, "open_dataset", lambda path, engine: "dataset")
    monkeypatch.setattr(_client, "download_to_path", lambda *_: None)

    _client.load_dataset(
        region="oahu",
        dataset_type="waves",
        save_path=Path("local.nc"),
        run_date=datetime(2025, 3, 1, 23, 59, 59),
    )

    assert recorded_run_dates == ["2025-03-01"]
