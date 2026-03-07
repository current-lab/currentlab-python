from __future__ import annotations

import os
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Generator

import requests

from ._exceptions import CurrentLabDownloadError

_CHUNK_SIZE = 65_536  # 64 KB


def _stream_to_file(url: str, dest: Path) -> None:
    """Download a URL to a file path using streaming to handle large files."""
    try:
        with requests.get(url, stream=True, timeout=300) as r:
            r.raise_for_status()
            with open(dest, "wb") as f:
                for chunk in r.iter_content(chunk_size=_CHUNK_SIZE):
                    f.write(chunk)
    except requests.RequestException as exc:
        raise CurrentLabDownloadError(f"Download failed: {exc}") from exc


def download_to_path(url: str, dest: Path) -> Path:
    """Download a file to a specific path, creating parent directories as needed."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    _stream_to_file(url, dest)
    return dest


@contextmanager
def temp_download(url: str) -> Generator[Path, None, None]:
    """Download a file to a temporary location, yielding the path, then clean up."""
    tmp = tempfile.NamedTemporaryFile(suffix=".nc", delete=False)
    tmp_path = Path(tmp.name)
    tmp.close()
    try:
        _stream_to_file(url, tmp_path)
        yield tmp_path
    finally:
        if tmp_path.exists():
            os.unlink(tmp_path)
