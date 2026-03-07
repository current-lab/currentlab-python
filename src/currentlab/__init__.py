"""currentlab — Python SDK for the Current Lab ocean/wind/wave data API."""

from ._client import RunDate, load_dataset
from ._exceptions import (
    CurrentLabAPIError,
    CurrentLabAuthError,
    CurrentLabDownloadError,
    CurrentLabError,
)

__version__ = "0.1.0"

__all__ = [
    "load_dataset",
    "RunDate",
    "CurrentLabError",
    "CurrentLabAPIError",
    "CurrentLabAuthError",
    "CurrentLabDownloadError",
    "__version__",
]
