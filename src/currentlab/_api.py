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


def _format_validation_error(response: requests.Response) -> str | None:
    """Extract a concise validation message from a 422 API response."""
    try:
        payload = response.json()
    except ValueError:
        return None

    detail = payload.get("detail")
    if not isinstance(detail, list):
        return None

    messages: list[str] = []
    for item in detail:
        if not isinstance(item, dict):
            continue
        loc = item.get("loc")
        msg = item.get("msg")
        input_value = item.get("input")

        field = loc[-1] if isinstance(loc, list) and loc else None
        if isinstance(field, str) and isinstance(msg, str):
            line = f"{field}: {msg}"
            if input_value is not None:
                line += f" (received: {input_value!r})"
            messages.append(line)

    if not messages:
        return None

    return "API validation failed: " + "; ".join(messages)


def request_gridded_file(
    region: str,
    dataset_type: str,
    dataset_source: str,
    file_format: str,
    run_date: str,
    api_key: str | None = None,
    base_url: str = DEFAULT_BASE_URL,
) -> dict[str, Any]:
    """POST to the gridded_files endpoint and return the first file entry."""
    key = _resolve_api_key(api_key)

    try:
        response = requests.post(
            url=f"{base_url}/v0/gridded_files",
            json={
                "region": region,
                "dataset_type": dataset_type,
                "dataset_source": dataset_source,
                "file_format": file_format,
                "run_date": run_date,
            },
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

    if response.status_code in (401, 403):
        raise CurrentLabAuthError(
            f"Authentication failed (HTTP {response.status_code}). "
            "Verify your API key is correct and has access to this resource."
        )

    try:
        response.raise_for_status()
    except requests.HTTPError as exc:
        if response.status_code == 422:
            validation_message = _format_validation_error(response)
            if validation_message:
                raise CurrentLabAPIError(validation_message) from exc
        raise CurrentLabAPIError(
            f"API request failed with HTTP {response.status_code}: {response.text}"
        ) from exc

    data = response.json().get("data", [])
    if not data:
        raise CurrentLabAPIError(
            "The API returned no files for the given parameters. "
            "Check that region, dataset_type, and run_date are valid."
        )

    return data[0]
