"""Shared report fixtures: a 2 × 2 grid over four days with hand-calculated areas."""

import csv

import numpy as np
import pytest
import xarray as xr


@pytest.fixture
def report_case(tmp_path):
    coords = {
        "time": np.arange("2022-07-01", "2022-07-05", dtype="datetime64[D]"),
        "lat": ("lat", [45.5, 45.6], {"units": "degrees_north"}),
        "lon": ("lon", [9.2, 9.3], {"units": "degrees_east"}),
    }
    dims = ("time", "lat", "lon")
    flags = np.array([
        [[0, 0], [0, 0]],
        [[-1, -1], [-1, -1]],
        [[1, -1], [0, 0]],
        [[1, 0], [0, 0]],
    ], dtype=np.int8)
    tx = np.where(flags == -1, np.nan, np.where(flags == 1, 36.0, 30.0))
    threshold = np.full(flags.shape, 32.0)
    attrs = {"contract_version": "1", "source": "Synthetic example"}
    events = xr.Dataset(
        {"tx_c": (dims, tx), "p90_c": (dims, threshold), "heatwave_flag": (dims, flags)},
        coords=coords, attrs=attrs,
    )
    events[["tx_c"]].to_netcdf(tmp_path / "target.nc")
    events.to_netcdf(tmp_path / "events.nc")
    labels = xr.Dataset(
        {"footprint_id": (dims, flags.astype(np.int32))},
        coords=coords, attrs={**attrs, "earth_radius_km": 6371.0088},
    )
    labels.to_netcdf(tmp_path / "footprints.nc")
    # One hot cell lies between 45.45 and 45.55°N, with a longitude width of 0.1°.
    low, high = np.deg2rad([45.45, 45.55])
    area = 6371.0088**2 * (np.sin(high) - np.sin(low)) * np.deg2rad(0.1)
    with (tmp_path / "footprints.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["date", "footprint_id", "cell_count", "area_km2", "peak_excess_c"])
        writer.writerows([[f"2022-07-0{day}", 1, 1, area, 4] for day in (3, 4)])
    return tmp_path, area
