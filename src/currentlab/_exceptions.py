class CurrentLabError(Exception):
    """Base exception for the Current Lab Python library."""


class CurrentLabAuthError(CurrentLabError):
    """Raised when API key is missing or authentication fails."""


class CurrentLabAPIError(CurrentLabError):
    """Raised when the API returns an unexpected or error response."""


class CurrentLabDownloadError(CurrentLabError):
    """Raised when a file download fails."""
