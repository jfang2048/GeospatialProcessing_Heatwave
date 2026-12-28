"""Check plotted values against a small, hand-calculated report case."""

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pytest
import xarray as xr

from heatwave.report import figures, main

matplotlib.use("Agg")


def test_figures_plot_observed_area_and_choose_earliest_peak(report_case):
    folder, area = report_case
    plots = figures(folder)
    try:
        temp = plots["temperature"].axes[0]
        np.testing.assert_allclose(temp.lines[0].get_ydata(), [30, np.nan, 36, 36])
        np.testing.assert_allclose(temp.lines[1].get_ydata(), [32, 32, 32, 32])
        np.testing.assert_array_equal(temp.collections[0].get_offsets()[:, 1], [36, 36])

        daily, coverage = plots["area"].axes
        np.testing.assert_allclose(daily.lines[0].get_ydata(), [0, np.nan, area, area])
        np.testing.assert_array_equal(coverage.lines[0].get_ydata(), [100, 0, 75, 100])
        assert len(daily.collections[0].get_offsets()) == 1

        peak = plots["footprints"].axes[0]
        assert "2022-07-03 UTC" in peak.get_title()
        mesh = peak.collections[0]
        coords = mesh.get_coordinates()
        np.testing.assert_allclose(coords[0, 0], [9.15, 45.45])
        np.testing.assert_allclose(coords[-1, -1], [9.35, 45.65])
        # Excess over P90: the footprint cell is 4 °C above, the unknown cell is masked.
        excess = mesh.get_array()
        np.testing.assert_array_equal(np.ma.getmaskarray(excess).ravel(), [False, True, False, False])
        np.testing.assert_allclose(excess.compressed(), [4, -2, -2])
        # One isolated footprint cell is outlined by four segments.
        assert np.isfinite(peak.lines[0].get_xdata().astype(float)).sum() == 8
    finally:
        for figure in plots.values():
            plt.close(figure)


def test_export_can_be_repeated(report_case):
    folder, _ = report_case
    output = folder / "report"
    args = ["--run-dir", str(folder), "--output-dir", str(output)]
    main(args)
    first = {path.name: path.read_bytes() for path in output.iterdir()}
    assert set(first) == {"temperature.png", "area.png", "footprints.png"}
    assert all(content.startswith(b"\x89PNG\r\n\x1a\n") for content in first.values())
    main(args)
    assert {path.name: path.read_bytes() for path in output.iterdir()} == first


def test_report_rejects_an_area_csv_from_a_different_run(report_case):
    folder, _ = report_case
    summary = folder / "footprints.csv"
    summary.write_text("date,footprint_id,area_km2\n2022-07-03,1,999\n", encoding="utf-8")
    with pytest.raises(ValueError, match="CSV areas disagree"):
        figures(folder)


def test_report_describes_a_season_without_qualifying_cells(report_case):
    folder, _ = report_case
    paths = (folder / "events.nc", folder / "footprints.nc")
    for path, variable in zip(paths, ("heatwave_flag", "footprint_id"), strict=True):
        ds = xr.load_dataset(path)
        ds[variable] = ds[variable].clip(max=0)
        ds.to_netcdf(path)
    (folder / "footprints.csv").write_text(
        "date,footprint_id,area_km2\n", encoding="utf-8",
    )
    plots = figures(folder)
    try:
        peak = plots["footprints"].axes[0]
        assert [label.get_text() for label in peak.texts] == ["No qualifying cells on observed days."]
        assert not peak.collections
    finally:
        for figure in plots.values():
            plt.close(figure)


def test_date_selection_and_pdf(report_case):
    folder, _ = report_case
    output = folder / "print"
    main(["--run-dir", str(folder), "--output-dir", str(output),
          "--date", "2022-07-04", "--format", "pdf"])
    for name in ("area", "temperature", "footprints"):
        assert (output / f"{name}.pdf").read_bytes().startswith(b"%PDF")
    with pytest.raises(ValueError, match="outside"):
        figures(folder, date="2022-08-01")


def test_scale_matches_central_parallel():
    from heatwave._style import scale_bar

    km, fraction = scale_bar(1.5, [45.1, 45.9])
    assert km == 20
    assert fraction * 6371.0088 * np.deg2rad(1.5) * np.cos(np.deg2rad(45.5)) == pytest.approx(km)
