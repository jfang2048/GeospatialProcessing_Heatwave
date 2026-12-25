"""Exercise the Footprints command without running Events first."""

import csv
from pathlib import Path

import numpy as np
import pytest
import xarray as xr

from heatwave.footprints.summarize import main, summarize

EXAMPLES = Path(__file__).resolve().parents[2] / "data/examples/synthetic"


def test_footprints_matches_hand_labelled_cells_and_summary(tmp_path):
    labels = tmp_path / "footprints.nc"
    summary = tmp_path / "footprints.csv"
    summarize(EXAMPLES / "events_fixture.nc", labels, summary)

    with xr.open_dataset(labels) as cube, (EXAMPLES / "worked_example.csv").open() as source:
        for row in csv.DictReader(source):
            cell = cube.footprint_id.sel(time=row["date"], lat=float(row["lat"]), lon=float(row["lon"]))
            assert cell.item() == int(row["footprint_id"])
        assert cube.footprint_id.attrs["grid_mapping"] == "crs"
        assert cube.crs.attrs["grid_mapping_name"] == "latitude_longitude"
    with summary.open() as source:
        rows = list(csv.DictReader(source))
    assert len(rows) == 6
    first = rows[0]
    assert (first["date"], first["footprint_id"], first["cell_count"]) == ("2022-06-01", "1", "2")
    assert float(first["peak_excess_c"]) == pytest.approx(2.0)


def _events(flags_by_day, lat=(45.4, 45.5, 45.6), lon=(9.1, 9.2, 9.3)):
    """Build a valid 92-day Events cube whose listed days carry the given flags."""
    dims = ("time", "lat", "lon")
    dates = np.arange("2022-06-01", "2022-09-01", dtype="datetime64[D]")
    flags = np.zeros((dates.size, len(lat), len(lon)), dtype=np.int8)
    for day, grid in flags_by_day.items():
        flags[day] = grid
    tx = np.where(flags == -1, np.nan, np.where(flags == 1, 33.0, 28.0)).astype(np.float32)
    # Give each hot cell a distinct excess so the peak can be checked.
    tx += np.where(flags == 1, np.arange(flags[0].size).reshape(flags[0].shape) / 10, 0)
    p90 = np.full(flags.shape, 30.0, dtype=np.float32)
    temperatures = {"units": "degC"}
    return xr.Dataset(
        {
            "tx_c": (dims, tx, temperatures),
            "p90_c": (dims, p90, temperatures),
            "excess_c": (dims, tx - p90, temperatures),
            "heatwave_flag": (dims, flags),
        },
        coords={
            "time": dates,
            "lat": ("lat", list(lat), {"units": "degrees_north"}),
            "lon": ("lon", list(lon), {"units": "degrees_east"}),
        },
        attrs={
            "contract_version": "1", "day_timezone": "UTC", "baseline_years": "1991, 1992",
            "percentile": 90, "window_days": 15, "minimum_reference_coverage": 0.9,
            "min_run_days": 3,
        },
    )


def _write(events, folder):
    path = folder / "events.nc"
    events.to_netcdf(path, encoding={"heatwave_flag": {"_FillValue": None}})
    return path


def _run(events, folder):
    labels, summary = folder / "footprints.nc", folder / "footprints.csv"
    summarize(_write(events, folder), labels, summary)
    with summary.open() as source:
        rows = list(csv.DictReader(source))
    return xr.load_dataset(labels).footprint_id.values, rows


def test_diagonal_cells_are_separate_and_ids_follow_row_order(tmp_path):
    grid = [[1, 0, 1],
            [0, 1, 0],
            [-1, 0, 1]]
    ids, rows = _run(_events({0: grid}), tmp_path)
    # Row 0 is the southernmost latitude, scanned west to east.
    np.testing.assert_array_equal(ids[0], [[1, 0, 2], [0, 3, 0], [-1, 0, 4]])
    assert [(r["date"], r["footprint_id"], r["cell_count"]) for r in rows] == [
        ("2022-06-01", str(i), "1") for i in range(1, 5)
    ]
    np.testing.assert_allclose([float(r["peak_excess_c"]) for r in rows], [3.0, 3.2, 3.4, 3.8], atol=1e-5)
    # Other days have no components and keep their background IDs.
    assert (ids[1:] == 0).all()


def test_edge_connected_cells_merge_and_areas_add_up(tmp_path):
    grid = [[1, 1, 0],
            [0, 1, 0],
            [0, 1, 1]]
    ids, rows = _run(_events({5: grid, 6: grid}), tmp_path)
    np.testing.assert_array_equal(ids[5], np.array(grid))
    assert [(r["date"], r["footprint_id"], r["cell_count"]) for r in rows] == [
        ("2022-06-06", "1", "5"), ("2022-06-07", "1", "5"),
    ]
    # Each latitude row spans 0.1° of longitude; sum the five cell areas by hand.
    radius, width = 6371.0088, np.deg2rad(0.1)
    def row_area(centre):
        south, north = np.deg2rad([centre - 0.05, centre + 0.05])
        return radius**2 * (np.sin(north) - np.sin(south)) * width
    expected = 2 * row_area(45.4) + row_area(45.5) + 2 * row_area(45.6)
    assert float(rows[0]["area_km2"]) == pytest.approx(expected, rel=1e-5)
    assert float(rows[0]["peak_excess_c"]) == pytest.approx(3.8, abs=1e-5)


def test_a_season_without_heatwaves_writes_only_the_header(tmp_path):
    ids, rows = _run(_events({3: [[-1, -1, -1], [0, 0, 0], [0, 0, 0]]}), tmp_path)
    assert rows == []
    assert (tmp_path / "footprints.csv").read_text() == (
        "date,footprint_id,cell_count,area_km2,peak_excess_c\n"
    )
    np.testing.assert_array_equal(ids[3, 0], [-1, -1, -1])
    assert ids.dtype == np.int32 and set(np.unique(ids)) == {-1, 0}


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda ds: ds.isel(time=slice(1, None)), "92 consecutive days"),
        (lambda ds: ds.assign_attrs(min_run_days=2), "min_run_days"),
        # Older xarray drops attributes in arithmetic, so restore the unit explicitly.
        (lambda ds: ds.assign(excess_c=(ds.excess_c + 1).assign_attrs(units="degC")), "excess_c disagrees"),
        (lambda ds: ds.assign(heatwave_flag=ds.heatwave_flag.where(ds.time.dt.day != 1, 2)),
         "codes -1, 0 and 1"),
        (lambda ds: ds.assign(heatwave_flag=ds.heatwave_flag.where(ds.time.dt.day != 1, -1)),
         "unknown flags disagree"),
        (lambda ds: ds.assign(heatwave_flag=ds.heatwave_flag.where(ds.time.dt.day != 1, 1)),
         "positive excess_c"),
    ],
)
def test_invalid_events_are_rejected(tmp_path, change, message):
    events = change(_events({}))
    with pytest.raises(ValueError, match=message):
        summarize(_write(events, tmp_path), tmp_path / "f.nc", tmp_path / "f.csv")
    assert not (tmp_path / "f.nc").exists() and not (tmp_path / "f.csv").exists()


def test_footprints_refuse_to_overwrite_or_reuse_paths(tmp_path, capsys):
    events = _write(_events({}), tmp_path)
    assert main(["--events", str(events), "--labels-out", str(events),
                 "--summary-out", str(tmp_path / "f.csv")]) == 1
    assert "must be distinct" in capsys.readouterr().err

    summary = tmp_path / "existing.csv"
    summary.write_text("keep me")
    with pytest.raises(FileExistsError):
        summarize(events, tmp_path / "f.nc", summary)
    assert summary.read_text() == "keep me"
    # Nothing is published unless both outputs can be written.
    assert not (tmp_path / "f.nc").exists()
