"""Check seasonal event connectivity and statistics on small, hand-labelled grids."""

import csv
from pathlib import Path

import numpy as np
import pytest
import xarray as xr

from heatwave.events.catalogue import catalogue, label_events, main

EXAMPLE = Path(__file__).resolve().parents[2] / "data/examples/synthetic/events_fixture.nc"


def _season(cells):
    """Set excess at selected (day, row, column) locations to isolate the linking rule."""
    dates = np.arange("2022-06-01", "2022-09-01", dtype="datetime64[D]")
    excess = np.zeros((len(dates), 5, 5))
    for position, value in cells.items():
        excess[position] = value
    flag = np.where(np.isnan(excess), -1, excess > 0).astype(np.int8)
    dims = ("time", "lat", "lon")
    units = {"units": "degC"}
    return xr.Dataset(
        {
            "heatwave_flag": (dims, flag),
            "tx_c": (dims, 30 + excess, units),
            "p90_c": (dims, np.full_like(excess, 30), units),
            "excess_c": (dims, excess, units),
        },
        coords={
            "time": dates,
            "lat": ("lat", np.arange(453, 458) / 10, {"units": "degrees_north"}),
            "lon": ("lon", np.arange(90, 95) / 10, {"units": "degrees_east"}),
        },
        attrs={
            "contract_version": "1", "baseline_years": "1991, 1992", "percentile": 90,
            "window_days": 15, "min_run_days": 3, "minimum_reference_coverage": 0.9,
        },
    )


def test_moving_region_with_overlap_counts_cells_once_and_uses_earliest_ties():
    events = _season({
        (2, 2, 1): 1, (2, 2, 2): 4,
        (3, 2, 2): 4, (3, 2, 3): 2,
        (4, 2, 3): 1,
    })
    labels, (row,) = label_events(events)
    np.testing.assert_array_equal(labels.event_id, events.heatwave_flag)
    assert (row.event_id, row.start, row.end, row.duration_days) == (1, "2022-06-03", "2022-06-05", 3)
    assert (row.cell_count, row.cell_days) == (3, 5)
    south, north = np.deg2rad([45.45, 45.55])
    expected_area = 6371.0088**2 * (np.sin(north) - np.sin(south)) * np.deg2rad(0.2)
    assert row.max_area_km2 == pytest.approx(expected_area)
    assert row.max_area_date == row.peak_date == "2022-06-03"
    assert row.peak_excess_c == 4
    assert row.mean_excess_c == pytest.approx(12 / 5)
    assert not row.touches_grid_edge and not row.touches_season_edge


@pytest.mark.parametrize("second", [
    (0, 3, 3),  # Same-day diagonal.
    (1, 3, 3),  # A diagonal move across days.
    (1, 2, 3),  # Even a one-cell shift needs overlap.
    (2, 2, 2),  # One intervening background day.
])
def test_only_shared_edges_or_same_cell_on_consecutive_days_link(second):
    first = (0, 2, 2)
    labels, rows = label_events(_season({first: 1, second: 2}))
    assert [row.event_id for row in rows] == [1, 2]
    assert labels.event_id.values[first] == 1
    assert labels.event_id.values[second] == 2


def test_later_bridge_merges_both_branches_even_if_they_split_again():
    events = _season({
        (3, 1, 2): 1, (3, 3, 2): 2,
        (4, 1, 2): 1, (4, 2, 2): 6, (4, 3, 2): 2,
        (5, 1, 2): 1, (5, 3, 2): 2,
    })
    labels, (row,) = label_events(events)
    np.testing.assert_array_equal(labels.event_id, events.heatwave_flag)
    assert (row.cell_count, row.cell_days, row.duration_days) == (3, 7, 3)
    assert row.max_area_date == row.peak_date == "2022-06-05"


def test_enclosed_event_does_not_contribute_to_surrounding_event():
    ring = {(6, y, x): 2 for y, x in np.ndindex(5, 5) if y in (0, 4) or x in (0, 4)}
    _, (ring_only,) = label_events(_season(ring))
    labels, (outer, inner) = label_events(_season({**ring, (6, 2, 2): 9}))
    assert outer == ring_only
    assert labels.event_id.values[6, 2, 2] == inner.event_id == 2
    assert (outer.cell_count, outer.peak_excess_c, outer.mean_excess_c) == (16, 2, 2)
    assert (inner.cell_count, inner.peak_excess_c, inner.mean_excess_c) == (1, 9, 9)
    assert outer.touches_grid_edge and not inner.touches_grid_edge


def test_unknown_breaks_an_event_and_ids_follow_start_then_grid_order():
    events = _season({
        (0, 3, 4): 2, (0, 1, 1): 1, (1, 1, 1): np.nan, (2, 1, 1): 4, (91, 2, 2): 1,
    })
    labels, rows = label_events(events)
    assert labels.event_id.values[0, 3, 4] == 2
    np.testing.assert_array_equal(labels.event_id.values[:3, 1, 1], [1, -1, 3])
    assert [row.touches_grid_edge for row in rows] == [False, True, False, False]
    assert [row.touches_season_edge for row in rows] == [True, True, False, True]


def test_empty_season_preserves_unknowns_and_writes_header_only(tmp_path):
    events = _season({(8, 1, 1): np.nan})
    source, labels, summary = (tmp_path / name for name in ("events.nc", "catalogue.nc", "catalogue.csv"))
    events.to_netcdf(source)
    catalogue(source, labels, summary)
    ids = xr.load_dataset(labels).event_id
    np.testing.assert_array_equal(ids, events.heatwave_flag)
    assert ids.dtype == np.int32 and "_FillValue" not in ids.encoding
    assert summary.read_text() == (
        "event_id,start,end,duration_days,cell_count,cell_days,max_area_km2,max_area_date,"
        "peak_excess_c,peak_date,mean_excess_c,touches_grid_edge,touches_season_edge\n"
    )


def test_command_matches_worked_example_and_protects_outputs(tmp_path, capsys):
    labels, summary = tmp_path / "catalogue.nc", tmp_path / "catalogue.csv"
    assert main(["--events", str(EXAMPLE), "--labels-out", str(labels), "--summary-out", str(summary)]) == 0
    with summary.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    assert [int(row["cell_days"]) for row in rows] == [6, 3]
    assert [round(float(row["max_area_km2"]), 2) for row in rows] == [173.63, 86.66]
    assert xr.load_dataset(labels).event_id.values[1, 1, 1] == -1
    original = summary.read_bytes()
    with pytest.raises(FileExistsError):
        catalogue(EXAMPLE, tmp_path / "fresh.nc", summary)
    assert not (tmp_path / "fresh.nc").exists() and summary.read_bytes() == original
    assert main(["--events", str(EXAMPLE), "--labels-out", str(EXAMPLE), "--summary-out", str(summary)]) == 1
    assert "must be distinct" in capsys.readouterr().err


def test_invalid_input_is_rejected_before_publishing(tmp_path):
    events = _season({(4, 1, 1): 2})
    with pytest.raises(ValueError, match="92 consecutive days"):
        label_events(events.isel(time=slice(1, None)))
    events.heatwave_flag.values[4, 1, 1] = 2
    source = tmp_path / "events.nc"
    events.to_netcdf(source)
    with pytest.raises(ValueError, match="codes -1, 0 and 1"):
        catalogue(source, tmp_path / "catalogue.nc", tmp_path / "catalogue.csv")
    assert not list(tmp_path.glob("catalogue.*"))
