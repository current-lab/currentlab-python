from __future__ import annotations

import os
from typing import Any

import requests

from ._exceptions import CurrentLabAPIError, CurrentLabAuthError

API_KEY_ENV_VAR = "CURRENT_LAB_API_KEY"
DEFAULT_BASE_URL = "https://api.current-lab.com"


def _resolve_api_key(api_key: str | None) -> str:
    if api_key:
        return api_key
    key = os.environ.get(API_KEY_ENV_VAR)
    if not key:
        raise CurrentLabAuthError(
            f"No API key found. Set the {API_KEY_ENV_VAR} environment variable "
            "or pass api_key= to load_dataset()."
        )
    return key


def _error_detail(response: requests.Response) -> str:
    """Build a readable message from a v1 error body: {"detail": str, "code": str}."""
    try:
        payload = response.json()
    except ValueError:
        return response.text

    if not isinstance(payload, dict):
        return response.text

    detail = payload.get("detail")
    code = payload.get("code")

    errors = payload.get("errors")
    if isinstance(errors, list):
        messages = [
            e["message"] for e in errors if isinstance(e, dict) and "message" in e
        ]
        if messages:
            detail = "; ".join(messages)

    if not isinstance(detail, str):
        return response.text
    return f"{detail} (code: {code})" if code else detail


def request_gridded_files(
    region: str,
    product: str,
    source: str = "auto",
    file_format: str = "netcdf",
    run_date: str | None = None,
    api_key: str | None = None,
    base_url: str = DEFAULT_BASE_URL,
) -> dict[str, Any]:
    """POST to /v1/gridded_files and return the parsed ``meta`` and ``files``."""
    key = _resolve_api_key(api_key)

    body: dict[str, Any] = {
        "region": region,
        "product": product,
        "source": source,
        "file_format": file_format,
    }
    if run_date is not None:
        body["run_date"] = run_date

    try:
        response = requests.post(
            url=f"{base_url}/v1/gridded_files",
            json=body,
            headers={"X-API-Key": key},
            timeout=30,
        )
    except requests.ConnectionError as exc:
        raise CurrentLabAPIError(
            f"Could not reach the Current Lab API at {base_url}. "
            "Check your network connection."
        ) from exc
    except requests.Timeout as exc:
        raise CurrentLabAPIError("Request to the Current Lab API timed out.") from exc

    status = response.status_code
    if status in (401, 403):
        raise CurrentLabAuthError(
            f"Authentication failed (HTTP {status}): {_error_detail(response)}"
        )

    if not response.ok:
        raise CurrentLabAPIError(
            f"API request failed (HTTP {status}): {_error_detail(response)}"
        )

    payload = response.json()
    if not payload.get("files"):
        raise CurrentLabAPIError(
            "The API returned no files for the given parameters. "
            "Check that region, product, source, and run_date are valid."
        )
    return payload
