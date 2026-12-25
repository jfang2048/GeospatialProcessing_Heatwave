"""Exercise Events using synthetic grids with known thresholds and flags."""

from pathlib import Path

import numpy as np
import pytest
import xarray as xr

from heatwave.events.detect import detect_events, flags_for_runs, main, run

EXAMPLES = Path(__file__).resolve().parents[2] / "data/examples/synthetic"


def test_events_matches_hand_labelled_fixture(tmp_path):
    result = tmp_path / "events.nc"
    run(EXAMPLES / "baseline_fixture.nc", EXAMPLES / "target_fixture.nc", result)

    with xr.open_dataset(result) as actual, xr.open_dataset(EXAMPLES / "events_fixture.nc") as expected:
        for name in ("tx_c", "p90_c", "excess_c", "heatwave_flag"):
            xr.testing.assert_allclose(actual[name], expected[name])
            assert actual[name].attrs["grid_mapping"] == "crs"


def test_events_uses_the_full_reference_window_and_requires_405_samples():
    season_starts = np.array([f"{year}-05-01" for year in range(1991, 2021)], dtype="datetime64[D]")
    season_days = np.arange(153, dtype="timedelta64[D]")
    baseline_dates = (season_starts[:, None] + season_days).ravel()
    month_days = np.array([day[5:] for day in np.datetime_as_string(baseline_dates, unit="D")])
    june_first_window = (month_days >= "05-25") & (month_days <= "06-08")
    baseline_tx = np.full((baseline_dates.size, 2, 2), 20.0, dtype=np.float32)

    # Adjacent out-of-window days would raise P90 if included.
    baseline_tx[(month_days == "05-24") | (month_days == "06-09")] = 50.0
    # Of the 450 samples, 45 are missing, 364 equal 20°C and 41 equal 30°C.
    window_samples = np.repeat([np.nan, 20.0, 30.0], [45, 364, 41])
    baseline_tx[june_first_window, 0, :] = window_samples[:, None]
    # Remove one more sample from the second cell, leaving 404 valid values.
    baseline_tx[np.flatnonzero(june_first_window)[45], 0, 1] = np.nan

    dims = ("time", "lat", "lon")
    grid = {"lat": [45.4, 45.5], "lon": [9.1, 9.2]}
    baseline = xr.Dataset({"tx_c": (dims, baseline_tx)}, coords={"time": baseline_dates, **grid})
    target_dates = np.arange("2022-06-01", "2022-06-04", dtype="datetime64[D]")
    target_tx = np.full((target_dates.size, 2, 2), 45.0, dtype=np.float32)
    target = xr.Dataset({"tx_c": (dims, target_tx)}, coords={"time": target_dates, **grid})

    first_days = detect_events(baseline, target).sel(time=slice("2022-06-01", "2022-06-03"))
    row = first_days.isel(lat=0)
    june_first = row.isel(time=0)

    # The zero-based linear P90 rank is 0.9 * (405 - 1) = 363.6.
    np.testing.assert_allclose(june_first.p90_c.values, [26.0, np.nan])
    np.testing.assert_allclose(june_first.excess_c.values, [19.0, np.nan])
    np.testing.assert_array_equal(row.heatwave_flag.values, [[1, -1], [1, 0], [1, 0]])


def test_runs_need_three_strict_exceedances_and_break_at_gaps():
    threshold = np.full((12, 1, 1), 30.0)
    tx = np.array([31, 31, 20,          # two hot days only
                   31, 31, 31, 31,      # four-day run, all marked
                   30,                  # equal to P90 is not hot
                   31, np.nan, 31, 31,  # a missing day breaks the run
                   ], dtype=np.float32)[:, None, None]
    flags = flags_for_runs(tx, threshold)
    np.testing.assert_array_equal(flags.ravel(), [0, 0, 0, 1, 1, 1, 1, 0, 0, -1, 0, 0])
    assert flags.dtype == np.int8

    # A missing threshold makes the day unknown even when the temperature exists.
    threshold[1] = np.nan
    np.testing.assert_array_equal(flags_for_runs(tx, threshold).ravel()[:3], [0, -1, 0])


def test_runs_at_the_season_edges_are_marked():
    tx = np.array([31, 31, 31, 20, 20, 31, 31, 31], dtype=np.float32)[:, None, None]
    flags = flags_for_runs(tx, np.full(tx.shape, 30.0))
    np.testing.assert_array_equal(flags.ravel(), [1, 1, 1, 0, 0, 1, 1, 1])


def _cube(dates, values, **grid):
    dims = ("time", "lat", "lon")
    grid = grid or {"lat": [45.4, 45.5], "lon": [9.1, 9.2]}
    return xr.Dataset({"tx_c": (dims, values)}, coords={"time": dates, **grid})


def _reference(value=20.0):
    starts = np.array([f"{year}-05-01" for year in range(2001, 2011)], dtype="datetime64[D]")
    dates = (starts[:, None] + np.arange(153, dtype="timedelta64[D]")).ravel()
    return _cube(dates, np.full((dates.size, 2, 2), value, dtype=np.float32))


def test_events_cover_june_to_august_and_mark_missing_target_dates_unknown():
    # A leap-year target with a hole: 10 July is absent from the file.
    dates = np.arange("2024-05-01", "2024-10-01", dtype="datetime64[D]")
    dates = dates[dates != np.datetime64("2024-07-10")]
    target = _cube(dates, np.full((dates.size, 2, 2), 25.0, dtype=np.float32))
    events = detect_events(_reference(), target)

    expected = np.arange("2024-06-01", "2024-09-01", dtype="datetime64[D]")
    np.testing.assert_array_equal(events.time.values.astype("datetime64[D]"), expected)
    assert events.sizes["time"] == 92
    gap = events.sel(time="2024-07-10")
    assert np.isnan(gap.tx_c).all() and np.isnan(gap.excess_c).all()
    np.testing.assert_allclose(gap.p90_c, 20.0)
    assert (gap.heatwave_flag == -1).all()
    assert (events.heatwave_flag.sel(time="2024-07-09") == 1).all()


def test_events_reject_grids_that_differ_and_multiple_target_years():
    dates = np.arange("2022-06-01", "2022-06-04", dtype="datetime64[D]")
    shifted = _cube(dates, np.zeros((3, 2, 2), np.float32), lat=[45.4, 45.6], lon=[9.1, 9.2])
    with pytest.raises(ValueError, match="lat grids differ"):
        detect_events(_reference(), shifted)

    two_years = np.array(["2021-07-01", "2022-07-01"], dtype="datetime64[D]")
    with pytest.raises(ValueError, match="one calendar year"):
        detect_events(_reference(), _cube(two_years, np.zeros((2, 2, 2), np.float32)))


def test_events_cli_rejects_bad_inputs_and_existing_outputs(tmp_path, capsys):
    baseline, target = EXAMPLES / "baseline_fixture.nc", EXAMPLES / "target_fixture.nc"
    assert main(["--baseline", str(baseline), "--target", str(baseline),
                 "--out", str(tmp_path / "e.nc")]) == 1
    assert "must be distinct" in capsys.readouterr().err

    hot = xr.load_dataset(target)
    hot.tx_c[0, 0, 0] = np.inf
    hot.to_netcdf(tmp_path / "inf.nc")
    with pytest.raises(ValueError, match="infinity"):
        run(baseline, tmp_path / "inf.nc", tmp_path / "e.nc")

    kelvin = xr.load_dataset(target)
    kelvin.tx_c.attrs["units"] = "K"
    kelvin.to_netcdf(tmp_path / "kelvin.nc")
    with pytest.raises(ValueError, match="degC"):
        run(baseline, tmp_path / "kelvin.nc", tmp_path / "e.nc")

    existing = tmp_path / "existing.nc"
    existing.write_bytes(b"keep me")
    with pytest.raises(FileExistsError):
        run(baseline, target, existing)
    assert existing.read_bytes() == b"keep me"
