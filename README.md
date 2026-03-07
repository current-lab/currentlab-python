# currentlab-python

Python SDK for the [Current Lab](https://current-lab.com) ocean, wind, and wave forecast data API. Call a single function and get back an [xarray](https://docs.xarray.dev) Dataset — no boilerplate needed.

## Installation

```bash
pip install currentlab
```

A NetCDF backend is required to open datasets. Install one alongside the SDK:

```bash
pip install "currentlab[netcdf4]"   # recommended
# or
pip install "currentlab[scipy]"
```

## Authentication

Set your API key as an environment variable:

```bash
export CURRENT_LAB_API_KEY="your-api-key"
```

Or use a `.env` file (see `.env.example`) and load it with [python-dotenv](https://pypi.org/project/python-dotenv/).

You can also pass the key directly to any function call via the `api_key=` argument.

## Quick start

```python
import currentlab

ds = currentlab.load_dataset(
    region="oahu",
    dataset_type="currents_surface",
)
print(ds)
```

## `load_dataset` reference

```python
currentlab.load_dataset(
    region,
    dataset_type,
    dataset_source="auto",
    file_format="netcdf",
    run_date="latest",
    *,
    save_dir=None,
    save_path=None,
    api_key=None,
    base_url="https://api.current-lab.com",
)
```

| Parameter | Type | Description |
|---|---|---|
| `region` | `str` | Region identifier, e.g. `"oahu"` |
| `dataset_type` | `str` | Dataset type, e.g. `"currents_surface"`, `"waves"`, `"wind"` |
| `dataset_source` | `str` | Model/source selection. Default `"auto"` lets the server pick the best available source |
| `file_format` | `str` | File format to request. Default `"netcdf"` |
| `run_date` | `str` | Forecast run date as `"YYYY-MM-DD"`, or `"latest"`. Default `"latest"` |
| `save_dir` | `str \| Path` | Directory to save the downloaded file. Filename is derived from the API response. File is reused on subsequent calls if it already exists |
| `save_path` | `str \| Path` | Exact path to save the file to. Reused on subsequent calls if it already exists. Mutually exclusive with `save_dir` |
| `api_key` | `str` | API key override. Falls back to `CURRENT_LAB_API_KEY` env var |
| `base_url` | `str` | API base URL override (useful for testing) |

Returns an `xr.Dataset`.

## Usage patterns

### Stream into memory (no file saved)

Data is downloaded to a temporary file, fully loaded into memory, and the temp file is cleaned up automatically.

```python
ds = currentlab.load_dataset(region="oahu", dataset_type="waves")
```

### Save to a directory

The filename is taken from the API response (`file_name` field). On subsequent calls with the same arguments, the existing file is used without re-downloading.

```python
ds = currentlab.load_dataset(
    region="oahu",
    dataset_type="waves",
    run_date="2025-03-01",
    save_dir="./data",
)
```

### Save to a specific path

```python
ds = currentlab.load_dataset(
    region="oahu",
    dataset_type="currents_surface",
    save_path="./data/oahu_currents_latest.nc",
)
```

### Specific run date

```python
ds = currentlab.load_dataset(
    region="oahu",
    dataset_type="wind",
    run_date="2025-03-01",
)
```

### Working with the dataset

The returned object is a standard xarray Dataset, so the full xarray API is available:

```python
import numpy as np
import currentlab

ds = currentlab.load_dataset(region="oahu", dataset_type="currents_surface")

# Compute current speed from u/v components
ds["speed"] = np.hypot(ds["u"], ds["v"])
ds["speed"].attrs["long_name"] = "Current Speed"
ds["speed"].attrs["units"] = "m/s"

print(ds["speed"].max().item())
```

## Error handling

```python
from currentlab import CurrentLabAuthError, CurrentLabAPIError, CurrentLabDownloadError

try:
    ds = currentlab.load_dataset(region="oahu", dataset_type="currents_surface")
except CurrentLabAuthError:
    print("Check your CURRENT_LAB_API_KEY.")
except CurrentLabAPIError as e:
    print(f"API error: {e}")
except CurrentLabDownloadError as e:
    print(f"Download failed: {e}")
```

All SDK exceptions inherit from `currentlab.CurrentLabError`.

## Single-file usage

If you prefer not to install the package, you can copy `src/currentlab/` into your project and import it directly. The only runtime dependencies are `requests` and `xarray` (plus a NetCDF backend).

## Development

```bash
git clone https://github.com/current-lab/current-lab-python
cd current-lab-python
pip install -e ".[dev]"
pytest
```
