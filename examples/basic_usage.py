"""
Basic usage examples for the currentlab Python library.

Set CURRENT_LAB_API_KEY in your environment before running:
    export CURRENT_LAB_API_KEY="your-api-key"
"""

import numpy as np

import currentlab
from currentlab import CurrentLabAPIError, CurrentLabAuthError, CurrentLabDownloadError

# ---------------------------------------------------------------------------
# 1. Stream directly into memory — no file is saved to disk
# ---------------------------------------------------------------------------
ds = currentlab.load_dataset(
    region="oahu",
    dataset_type="currents_surface",
)
print(ds)

# ---------------------------------------------------------------------------
# 2. Save to a directory — file is reused on subsequent calls
# ---------------------------------------------------------------------------
ds = currentlab.load_dataset(
    region="oahu",
    dataset_type="currents_surface",
    save_dir="./data",
)

# ---------------------------------------------------------------------------
# 3. Save to a specific path
# ---------------------------------------------------------------------------
ds = currentlab.load_dataset(
    region="oahu",
    dataset_type="currents_surface",
    save_path="./data/oahu_currents_latest.nc",
)

# ---------------------------------------------------------------------------
# 4. Request a specific run date
# ---------------------------------------------------------------------------
ds = currentlab.load_dataset(
    region="oahu",
    dataset_type="wave",
    dataset_source="highres",
    run_date="2026-03-09",
    save_dir="./data",
)

# ---------------------------------------------------------------------------
# 5. Working with the dataset
# ---------------------------------------------------------------------------
ds = currentlab.load_dataset(region="oahu", dataset_type="currents_surface")

# Compute current speed from u/v components
ds["speed"] = np.hypot(ds["u"], ds["v"])
ds["speed"].attrs["long_name"] = "Current Speed"
ds["speed"].attrs["units"] = "m/s"

print(ds["speed"].max().item(), "m/s max surface current speed")

# ---------------------------------------------------------------------------
# 6. Error handling
# ---------------------------------------------------------------------------

try:
    ds = currentlab.load_dataset(region="fake_region", dataset_type="currents_surface")
except CurrentLabAuthError:
    print("Check your CURRENT_LAB_API_KEY.")
except CurrentLabAPIError as e:
    print(f"API error: {e}")
except CurrentLabDownloadError as e:
    print(f"Download failed: {e}")
