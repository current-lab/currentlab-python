from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Optional, Union

import xarray as xr

from ._api import DEFAULT_BASE_URL, request_gridded_file
from ._download import download_to_path, temp_download

RunDate = Union[str, date, datetime]


def _coerce_run_date(run_date: RunDate) -> str:
    """Normalise run_date to the YYYY-MM-DD string the API expects.

    ``datetime`` is intentionally handled before ``date`` because
    ``datetime`` is a subclass of ``date``.
    """
    if isinstance(run_date, datetime):
        return run_date.strftime("%Y-%m-%d")
    if isinstance(run_date, date):
        return run_date.strftime("%Y-%m-%d")
    return run_date  # already a string (e.g. "latest" or "YYYY-MM-DD")


def load_dataset(
    region: str,
    dataset_type: str,
    dataset_source: str = "auto",
    file_format: str = "netcdf",
    run_date: RunDate = "latest",
    *,
    save_dir: Optional[Union[str, Path]] = None,
    save_path: Optional[Union[str, Path]] = None,
    api_key: Optional[str] = None,
    base_url: str = DEFAULT_BASE_URL,
) -> xr.Dataset:
    """Load a Current Lab gridded forecast dataset as an xarray Dataset.

    Parameters
    ----------
    region : str
        Region identifier, e.g. ``"oahu"``.
    dataset_type : str
        Dataset type, e.g. ``"currents_surface"``, ``"waves"``, ``"wind"``.
    dataset_source : str, optional
        Model or data source. Defaults to ``"auto"`` (server-selected best source).
    file_format : str, optional
        File format to request. Defaults to ``"netcdf"``.
    run_date : str, date, or datetime, optional
        Forecast run date. Accepts a ``datetime.date``, ``datetime.datetime``
        (time component is ignored), or a ``"YYYY-MM-DD"`` string. Pass
        ``"latest"`` to request the most recent available run. Defaults to
        ``"latest"``.
    save_dir : str or Path, optional
        Directory in which to save the downloaded file. The filename is taken from
        the API response. If the file already exists it is loaded without
        re-downloading. Mutually exclusive with *save_path*.
    save_path : str or Path, optional
        Exact file path to save the download to. If the file already exists it is
        loaded without re-downloading. Takes precedence over *save_dir* if both are
        somehow provided (raises ``ValueError`` instead — pass one or the other).
    api_key : str, optional
        Current Lab API key. Defaults to the ``CURRENT_LAB_API_KEY`` environment
        variable.
    base_url : str, optional
        API base URL. Defaults to ``"https://api.current-lab.com"``.

    Returns
    -------
    xr.Dataset
        The requested forecast dataset.

    Examples
    --------
    Stream directly into memory (no file saved):

    >>> ds = currentlab.load_dataset(region="oahu", dataset_type="currents_surface")

    Save to a directory and reuse on subsequent calls:

    >>> ds = currentlab.load_dataset(
    ...     region="oahu",
    ...     dataset_type="waves",
    ...     save_dir="./data",
    ... )
    """
    if save_dir is not None and save_path is not None:
        raise ValueError("Provide either save_dir or save_path, not both.")

    file_info = request_gridded_file(
        region=region,
        dataset_type=dataset_type,
        dataset_source=dataset_source,
        file_format=file_format,
        run_date=_coerce_run_date(run_date),
        api_key=api_key,
        base_url=base_url,
    )

    download_url: str = file_info["download_url"]
    remote_filename: str = file_info["file_name"]

    if save_path is not None:
        dest = Path(save_path)
        if not dest.exists():
            download_to_path(download_url, dest)
        return xr.open_dataset(dest, engine="netcdf4")

    if save_dir is not None:
        dest = Path(save_dir) / remote_filename
        if not dest.exists():
            download_to_path(download_url, dest)
        return xr.open_dataset(dest, engine="netcdf4")

    # No save location — stream to a temp file, load fully into memory, then clean up.
    with temp_download(download_url) as tmp_path:
        with xr.open_dataset(tmp_path, engine="netcdf4") as ds:
            return ds.load()
