from __future__ import annotations

from typing import Any

import pytest
import requests

from currentlab import _api
from currentlab._exceptions import CurrentLabAPIError, CurrentLabAuthError


class FakeResponse:
    def __init__(self, status_code: int, payload: Any = None, text: str = "") -> None:
        self.status_code = status_code
        self._payload = payload
        self.text = text

    @property
    def ok(self) -> bool:
        return self.status_code < 400

    def json(self) -> Any:
        if self._payload is None:
            raise ValueError("no json")
        return self._payload


def _files_payload(*names: str) -> dict:
    return {
        "meta": {"region": "oahu", "product": "wave", "total_files": len(names)},
        "files": [
            {"sequence_id": i, "url": f"https://example.com/{n}", "file_name": n}
            for i, n in enumerate(names)
        ],
    }


def _request(**overrides: Any) -> dict:
    kwargs = {"region": "oahu", "product": "wave", "api_key": "key"}
    kwargs.update(overrides)
    return _api.request_gridded_files(**kwargs)


def test_resolve_api_key_prefers_argument(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(_api.API_KEY_ENV_VAR, raising=False)
    assert _api._resolve_api_key("inline-key") == "inline-key"


def test_resolve_api_key_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(_api.API_KEY_ENV_VAR, "env-key")
    assert _api._resolve_api_key(None) == "env-key"


def test_resolve_api_key_missing_raises_auth_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv(_api.API_KEY_ENV_VAR, raising=False)
    with pytest.raises(CurrentLabAuthError, match="No API key found"):
        _api._resolve_api_key(None)


def test_sends_expected_payload_and_headers(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict = {}

    def fake_post(**kwargs):
        captured.update(kwargs)
        return FakeResponse(200, _files_payload("f.nc"))

    monkeypatch.setattr(_api.requests, "post", fake_post)

    _request(
        product="currents_surface",
        run_date="2025-03-01",
        api_key="test-key",
        base_url="https://api.example.com",
    )

    assert captured["url"] == "https://api.example.com/v1/gridded_files"
    assert captured["headers"] == {"X-API-Key": "test-key"}
    assert captured["timeout"] == 30
    assert captured["json"] == {
        "region": "oahu",
        "product": "currents_surface",
        "source": "auto",
        "file_format": "netcdf",
        "run_date": "2025-03-01",
    }


def test_omits_run_date_when_none(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict = {}

    def fake_post(**kwargs):
        captured.update(kwargs)
        return FakeResponse(200, _files_payload("f.nc"))

    monkeypatch.setattr(_api.requests, "post", fake_post)
    _request()
    assert "run_date" not in captured["json"]


def test_returns_full_response(monkeypatch: pytest.MonkeyPatch) -> None:
    payload = _files_payload("first.nc", "second.nc")
    monkeypatch.setattr(_api.requests, "post", lambda **_: FakeResponse(200, payload))
    assert _request() == payload


@pytest.mark.parametrize("status", [401, 403])
def test_auth_error_includes_server_detail(
    monkeypatch: pytest.MonkeyPatch, status: int
) -> None:
    body = {"detail": "API key header missing", "code": "permissions_error"}
    monkeypatch.setattr(_api.requests, "post", lambda **_: FakeResponse(status, body))

    with pytest.raises(CurrentLabAuthError, match="API key header missing"):
        _request()


def test_not_found_error_includes_detail_and_code(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    body = {
        "detail": "No data found for oahu:wave:highres:netcdf.",
        "code": "no_data_found",
    }
    monkeypatch.setattr(_api.requests, "post", lambda **_: FakeResponse(404, body))

    with pytest.raises(
        CurrentLabAPIError, match=r"HTTP 404.*No data found.*no_data_found"
    ):
        _request()


def test_validation_error_lists_field_messages(monkeypatch: pytest.MonkeyPatch) -> None:
    body = {
        "detail": "Invalid request: 2 validation errors. See 'errors' for details.",
        "code": "validation_error",
        "errors": [
            {
                "location": "body",
                "field": "product",
                "message": "Invalid value for 'product': bad",
            },
            {
                "location": "body",
                "field": "region",
                "message": "Missing required field 'region'.",
            },
        ],
    }
    monkeypatch.setattr(_api.requests, "post", lambda **_: FakeResponse(422, body))

    with pytest.raises(
        CurrentLabAPIError, match=r"'product': bad; Missing required field"
    ):
        _request()


def test_non_json_error_falls_back_to_text(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        _api.requests, "post", lambda **_: FakeResponse(502, None, text="Bad Gateway")
    )
    with pytest.raises(CurrentLabAPIError, match="HTTP 502.*Bad Gateway"):
        _request()


def test_empty_files_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        _api.requests, "post", lambda **_: FakeResponse(200, {"meta": {}, "files": []})
    )
    with pytest.raises(CurrentLabAPIError, match="returned no files"):
        _request()


def test_connection_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    def raise_connection_error(**_):
        raise requests.ConnectionError("offline")

    monkeypatch.setattr(_api.requests, "post", raise_connection_error)
    with pytest.raises(CurrentLabAPIError, match="Could not reach the Current Lab API"):
        _request()


def test_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    def raise_timeout(**_):
        raise requests.Timeout("timeout")

    monkeypatch.setattr(_api.requests, "post", raise_timeout)
    with pytest.raises(CurrentLabAPIError, match="timed out"):
        _request()
