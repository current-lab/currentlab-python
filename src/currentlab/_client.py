from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Optional, Union

import xarray as xr

from ._api import DEFAULT_BASE_URL, request_gridded_files
from ._download import download_to_path, temp_download

RunDate = Union[str, date, datetime]


def _coerce_run_date(run_date: RunDate) -> str:
    """Normalise run_date to the YYYY-MM-DD string the API expects.

    ``datetime`` is a subclass of ``date``, so both are handled by the same branch
    and the time component is dropped.
    """
    if isinstance(run_date, date):
        return run_date.strftime("%Y-%m-%d")
    return run_date


def load_dataset(
    region: str,
    product: str,
    source: str = "auto",
    run_date: RunDate = "latest",
    *,
    save_dir: Optional[Union[str, Path]] = None,
    save_path: Optional[Union[str, Path]] = None,
    api_key: Optional[str] = None,
    base_url: str = DEFAULT_BASE_URL,
) -> xr.Dataset:
    """Load a Current Lab gridded forecast file as an xarray Dataset.

    Parameters
    ----------
    region : str
        Region identifier, e.g. ``"oahu"``. Your accessible regions are listed by
        the ``/v1/auth/permissions`` endpoint.
    product : str
        One of ``"currents_surface"``, ``"wind_10m"``, ``"wave"``, ``"ocean_3d"``.
    source : str, optional
        Dataset source. Defaults to ``"auto"`` (server-selected best source).
    run_date : str, date, or datetime, optional
        Forecast run date as a ``datetime.date``, ``datetime.datetime`` (time
        component is ignored), ``"YYYY-MM-DD"`` string, or ``"latest"`` for the
        most recent run. Defaults to ``"latest"``.
    save_dir : str or Path, optional
        Directory in which to save the downloaded file. The filename is taken from
        the API response. If the file already exists it is loaded without
        re-downloading. Mutually exclusive with *save_path*.
    save_path : str or Path, optional
        Exact file path to save the download to. If the file already exists it is
        loaded directly, without calling the API. Mutually exclusive with
        *save_dir*.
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

    >>> ds = currentlab.load_dataset(region="oahu", product="currents_surface")

    Save to a directory and reuse on subsequent calls:

    >>> ds = currentlab.load_dataset(region="oahu", product="wave", save_dir="./data")
    """
    if save_dir is not None and save_path is not None:
        raise ValueError("Provide either save_dir or save_path, not both.")

    if save_path is not None and Path(save_path).exists():
        return xr.open_dataset(Path(save_path), engine="netcdf4")

    response = request_gridded_files(
        region=region,
        product=product,
        source=source,
        file_format="netcdf",
        run_date=_coerce_run_date(run_date),
        api_key=api_key,
        base_url=base_url,
    )
    file_info = min(response["files"], key=lambda f: f.get("sequence_id", 0))
    download_url: str = file_info["url"]

    if save_path is not None or save_dir is not None:
        if save_path is not None:
            dest = Path(save_path)
        else:
            dest = Path(save_dir) / file_info["file_name"]
        if not dest.exists():
            download_to_path(download_url, dest)
        return xr.open_dataset(dest, engine="netcdf4")

    with temp_download(download_url) as tmp_path:
        with xr.open_dataset(tmp_path, engine="netcdf4") as ds:
            return ds.load()
