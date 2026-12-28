"""Check the interactive figures against the same hand-calculated case as the static report."""

import numpy as np
import pytest

pytest.importorskip("plotly")

from heatwave.interactive import _outline, figures, main


def test_hover_values_match_the_case(report_case):
    folder, area = report_case
    plots = figures(folder)

    p90, tx, hot = plots["temperature"].data
    np.testing.assert_allclose(tx.y, [30, np.nan, 36, 36])
    np.testing.assert_allclose(p90.y, [32, 32, 32, 32])
    np.testing.assert_allclose(tx.customdata, [-2, np.nan, 4, 4])
    np.testing.assert_array_equal(hot.y, [36, 36])
    # Days 3 and 4 form one shaded run that covers both whole UTC days.
    (run,) = plots["temperature"].layout.shapes
    assert str(run.x0).startswith("2022-07-02T12") and str(run.x1).startswith("2022-07-04T12")

    daily, partial, known = plots["area"].data
    np.testing.assert_allclose(daily.y, [0, np.nan, area, area])
    np.testing.assert_array_equal(np.asarray(daily.customdata)[:, :2], [[0, 0], [0, 0], [1, 1], [1, 1]])
    assert len(partial.x) == 1
    np.testing.assert_array_equal(known.y, [100, 0, 75, 100])


def test_map_starts_on_the_earliest_peak_and_keeps_every_day(report_case):
    folder, _ = report_case
    fig = figures(folder)["footprints"]
    assert [frame.name for frame in fig.frames] == [f"2022-07-0{day}" for day in range(1, 5)]
    assert fig.layout.sliders[0].active == 2
    assert fig.layout.title.text.startswith("2022-07-03 UTC")

    unknown, heat, edge, tags = fig.data
    np.testing.assert_allclose(heat.x, [9.15, 9.25, 9.35])
    np.testing.assert_allclose(heat.y, [45.45, 45.55, 45.65])
    np.testing.assert_allclose(heat.z, [[4, np.nan], [-2, -2]])
    np.testing.assert_allclose(unknown.z, [[np.nan, 1], [np.nan, np.nan]])
    assert heat.customdata[0][0][2] == "footprint 1"
    assert list(tags.text) == ["1"]
    # One isolated cell has four outline segments separated by gaps.
    assert len(edge.x) == 12

    wholly_unknown = fig.frames[1]
    assert wholly_unknown.layout.title.text == "2022-07-02 UTC · all cells unknown"


def test_outline_skips_edges_shared_inside_a_footprint():
    layer = np.array([[1, 1], [0, 2]])
    xs, ys = _outline(layer, [0, 1, 2], [0, 1, 2])
    segments = {
        tuple(sorted([(xs[i], ys[i]), (xs[i + 1], ys[i + 1])])) for i in range(0, len(xs), 3)
    }
    # Footprint 1 is a 2 × 1 block (6 edges) and footprint 2 a single cell (4 edges).
    # They share one edge, and the edge inside footprint 1 is not drawn.
    assert len(xs) == 3 * 10
    assert len(segments) == 9
    assert ((1, 0), (1, 1)) not in segments
    assert ((1, 1), (2, 1)) in segments


def test_html_export(report_case, capsys):
    folder, _ = report_case
    output = folder / "interactive"
    main(["--run-dir", str(folder), "--output-dir", str(output)])
    pages = sorted(path.name for path in output.iterdir())
    assert pages == ["area.html", "footprints.html", "temperature.html"]
    html = (output / "footprints.html").read_text(encoding="utf-8")
    assert "cdn.plot.ly" in html and "2022-07-03" in html
    assert capsys.readouterr().out.count(".html") == 3


def test_same_map_colours_across_dates_and_exports(report_case):
    import matplotlib.pyplot as plt
    from matplotlib.colors import to_hex

    from heatwave import report

    folder, _ = report_case
    plots = report.figures(folder, date="2022-07-04")
    try:
        ax = plots["footprints"].axes[0]
        assert "2022-07-04 UTC" in ax.get_title()
        mesh = ax.collections[0]
        for frame in figures(folder)["footprints"].frames:
            heat = frame.data[1]
            assert (heat.zmin, heat.zmax) == mesh.get_clim() == (-4, 4)
            assert heat.zsmooth is False
            for position, colour in heat.colorscale:
                assert to_hex(mesh.cmap(float(position))) == colour
    finally:
        for plot in plots.values():
            plt.close(plot)
