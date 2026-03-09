from __future__ import annotations

import pytest
import requests

from currentlab import _api
from currentlab._exceptions import CurrentLabAPIError, CurrentLabAuthError


def test_resolve_api_key_prefers_argument(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(_api.API_KEY_ENV_VAR, raising=False)
    assert _api._resolve_api_key("inline-key") == "inline-key"


def test_resolve_api_key_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(_api.API_KEY_ENV_VAR, "env-key")
    assert _api._resolve_api_key(None) == "env-key"


def test_resolve_api_key_missing_raises_auth_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(_api.API_KEY_ENV_VAR, raising=False)
    with pytest.raises(CurrentLabAuthError, match="No API key found"):
        _api._resolve_api_key(None)


def test_request_gridded_file_raises_auth_error_on_401(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeResponse:
        status_code = 401
        text = "Unauthorized"

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, list[dict[str, str]]]:
            return {"data": []}

    monkeypatch.setattr(_api.requests, "post", lambda **_: FakeResponse())

    with pytest.raises(CurrentLabAuthError, match="Authentication failed"):
        _api.request_gridded_file(
            region="oahu",
            dataset_type="waves",
            dataset_source="auto",
            file_format="netcdf",
            run_date="latest",
            api_key="key",
        )


def test_request_gridded_file_raises_api_error_on_connection_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def raise_connection_error(**_):
        raise requests.ConnectionError("offline")

    monkeypatch.setattr(_api.requests, "post", raise_connection_error)

    with pytest.raises(CurrentLabAPIError, match="Could not reach the Current Lab API"):
        _api.request_gridded_file(
            region="oahu",
            dataset_type="waves",
            dataset_source="auto",
            file_format="netcdf",
            run_date="latest",
            api_key="key",
        )


def test_request_gridded_file_returns_first_data_entry(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeResponse:
        status_code = 200
        text = ""

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, list[dict[str, str]]]:
            return {
                "data": [
                    {"download_url": "https://example.com/first.nc", "file_name": "first.nc"},
                    {"download_url": "https://example.com/second.nc", "file_name": "second.nc"},
                ]
            }

    monkeypatch.setattr(_api.requests, "post", lambda **_: FakeResponse())

    file_info = _api.request_gridded_file(
        region="oahu",
        dataset_type="waves",
        dataset_source="auto",
        file_format="netcdf",
        run_date="latest",
        api_key="key",
    )

    assert file_info["file_name"] == "first.nc"


def test_request_gridded_file_raises_api_error_on_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def raise_timeout(**_):
        raise requests.Timeout("timeout")

    monkeypatch.setattr(_api.requests, "post", raise_timeout)

    with pytest.raises(CurrentLabAPIError, match="timed out"):
        _api.request_gridded_file(
            region="oahu",
            dataset_type="waves",
            dataset_source="auto",
            file_format="netcdf",
            run_date="latest",
            api_key="key",
        )


def test_request_gridded_file_raises_api_error_on_http_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeResponse:
        status_code = 500
        text = "Internal Server Error"

        def raise_for_status(self) -> None:
            raise requests.HTTPError("server error")

        def json(self) -> dict[str, list[dict[str, str]]]:
            return {"data": []}

    monkeypatch.setattr(_api.requests, "post", lambda **_: FakeResponse())

    with pytest.raises(CurrentLabAPIError, match="HTTP 500"):
        _api.request_gridded_file(
            region="oahu",
            dataset_type="waves",
            dataset_source="auto",
            file_format="netcdf",
            run_date="latest",
            api_key="key",
        )


def test_request_gridded_file_raises_api_error_when_data_is_empty(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeResponse:
        status_code = 200
        text = ""

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, list[dict[str, str]]]:
            return {"data": []}

    monkeypatch.setattr(_api.requests, "post", lambda **_: FakeResponse())

    with pytest.raises(CurrentLabAPIError, match="returned no files"):
        _api.request_gridded_file(
            region="oahu",
            dataset_type="waves",
            dataset_source="auto",
            file_format="netcdf",
            run_date="latest",
            api_key="key",
        )


def test_request_gridded_file_sends_expected_payload_and_headers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured_kwargs: dict = {}

    class FakeResponse:
        status_code = 200
        text = ""

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, list[dict[str, str]]]:
            return {"data": [{"download_url": "https://example.com/f.nc", "file_name": "f.nc"}]}

    def fake_post(**kwargs):
        captured_kwargs.update(kwargs)
        return FakeResponse()

    monkeypatch.setattr(_api.requests, "post", fake_post)

    _api.request_gridded_file(
        region="oahu",
        dataset_type="currents_surface",
        dataset_source="auto",
        file_format="netcdf",
        run_date="2025-03-01",
        api_key="test-key",
        base_url="https://api.example.com",
    )

    assert captured_kwargs["url"] == "https://api.example.com/v0/gridded_files"
    assert captured_kwargs["headers"] == {"X-API-Key": "test-key"}
    assert captured_kwargs["timeout"] == 30
    assert captured_kwargs["json"] == {
        "region": "oahu",
        "dataset_type": "currents_surface",
        "dataset_source": "auto",
        "file_format": "netcdf",
        "run_date": "2025-03-01",
    }


def test_request_gridded_file_formats_422_validation_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeResponse:
        status_code = 422
        text = "Unprocessable Entity"

        def raise_for_status(self) -> None:
            raise requests.HTTPError("validation error")

        def json(self) -> dict:
            return {
                "detail": [
                    {
                        "loc": ["body", "dataset_type"],
                        "msg": "Input should be 'currents_surface', 'wind_10m', 'wave' or 'ocean_3d'",
                        "input": "waves",
                    }
                ]
            }

    monkeypatch.setattr(_api.requests, "post", lambda **_: FakeResponse())

    with pytest.raises(CurrentLabAPIError, match="API validation failed"):
        _api.request_gridded_file(
            region="oahu",
            dataset_type="waves",
            dataset_source="auto",
            file_format="netcdf",
            run_date="latest",
            api_key="key",
        )


def test_format_validation_error_returns_none_for_unexpected_payload() -> None:
    class FakeResponse:
        def json(self) -> dict:
            return {"error": "something else"}

    assert _api._format_validation_error(FakeResponse()) is None
