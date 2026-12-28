"""Interactive Plotly versions of the report figures for Jupyter and HTML pages.

Every figure reads the same checked case as :mod:`heatwave.report`, so a value seen
on hover is the value used by the static figures. Install the optional extra with
``python -m pip install -e '.[interactive]'``.
"""

import argparse
from importlib.resources import files
from pathlib import Path

import numpy as np
import plotly.graph_objects as go
import plotly.io as pio
from plotly.subplots import make_subplots

from heatwave._style import (
    AREA,
    EXCESS_SCALE,
    GRID,
    HEATWAVE,
    INK,
    LIMIT,
    MUTED,
    RIVER,
    TEMPERATURE,
    THRESHOLD,
    UNKNOWN,
    map_aspect,
    milan_reference,
)
from heatwave.footprints.summarize import cell_edges
from heatwave.report import DEFAULT_CASE, DEFAULT_OUTPUT, _outline, load_case

SURFACE = "white"

pio.templates["heatwave"] = go.layout.Template(
    layout=go.Layout(
        font={"family": "Inter, 'Segoe UI', Roboto, sans-serif", "size": 13, "color": INK},
        title={"font": {"size": 17}, "x": 0.01, "xanchor": "left"},
        paper_bgcolor=SURFACE,
        plot_bgcolor=SURFACE,
        colorway=[TEMPERATURE, THRESHOLD, HEATWAVE, AREA],
        hoverlabel={"bgcolor": "white", "bordercolor": GRID, "font": {"color": INK}},
        legend={"orientation": "h", "y": 1.02, "yanchor": "bottom", "x": 0, "bgcolor": "rgba(0,0,0,0)"},
        margin={"l": 64, "r": 24, "t": 88, "b": 48},
        xaxis={"gridcolor": GRID, "linecolor": GRID, "zeroline": False, "ticks": ""},
        yaxis={"gridcolor": GRID, "linecolor": GRID, "zeroline": False, "ticks": ""},
    ),
)
TEMPLATE = "heatwave"
CONFIG = {"displaylogo": False, "responsive": True}


def _runs(mask):
    """Return (start, stop) index pairs of consecutive True values."""
    padded = np.r_[False, mask, False].astype(np.int8)
    edges = np.flatnonzero(np.diff(padded))
    return list(zip(edges[::2], edges[1::2], strict=True))


def temperature(case, latitude=45.5, longitude=9.2):
    """Daily maximum and local P90 at the nearest cell, with heatwave runs shaded.

    Drag the range slider or the plot to zoom; hover shows the excess for each day.
    """
    cell = case.events.sel(lat=latitude, lon=longitude, method="nearest")
    dates = cell.time.values
    tx, p90 = cell.tx_c.values, cell.p90_c.values
    hot = cell.heatwave_flag.values == 1
    fig = go.Figure()
    fig.add_scatter(
        x=dates, y=p90, name="Local P90", mode="lines",
        line={"color": THRESHOLD, "width": 2, "dash": "dash"},
        hovertemplate="P90 %{y:.1f} °C<extra></extra>",
    )
    fig.add_scatter(
        x=dates, y=tx, name="Daily maximum", mode="lines",
        line={"color": TEMPERATURE, "width": 2}, customdata=tx - p90,
        hovertemplate="Max %{y:.1f} °C · excess %{customdata:+.1f} °C<extra></extra>",
    )
    fig.add_scatter(
        x=dates[hot], y=tx[hot], name="Heatwave day", mode="markers",
        marker={"color": HEATWAVE, "size": 8, "line": {"color": SURFACE, "width": 2}},
        hoverinfo="skip",
    )
    for start, stop in _runs(hot):
        # Shade whole UTC days so a one-day bar is visible.
        fig.add_vrect(
            x0=dates[start] - np.timedelta64(12, "h"), x1=dates[stop - 1] + np.timedelta64(12, "h"),
            fillcolor=HEATWAVE, opacity=0.13, line_width=0, layer="below",
        )
    year = np.datetime_as_string(dates[0], unit="Y")
    fig.update_layout(
        template=TEMPLATE, height=420, hovermode="x unified",
        title=f"{year} temperature at {cell.lat.item():.2f}°N, {cell.lon.item():.2f}°E",
        yaxis_title="Temperature (°C)",
        xaxis={"rangeslider": {"visible": True, "thickness": 0.08}, "hoverformat": "%d %b %Y UTC"},
    )
    return fig


def area(case):
    """Daily affected area, with a coverage panel for incomplete observations."""
    dates, observed, coverage = case.dates, case.area, case.coverage
    partial = (coverage > 0) & (coverage < 1)
    ids = case.ids.values
    counts = [len(np.unique(day[day > 0])) for day in ids]
    cells = (ids > 0).sum(axis=(1, 2))
    full = np.all(coverage == 1)
    fig = make_subplots(rows=1 if full else 2, cols=1, shared_xaxes=True,
                        row_heights=[1] if full else [0.75, 0.25], vertical_spacing=0.06)
    fig.add_bar(
        x=dates, y=observed, name="Observed affected area", marker_color=AREA, showlegend=False,
        customdata=np.c_[counts, cells, 100 * coverage],
        hovertemplate=(
            "%{y:,.0f} km² · %{customdata[0]} footprint(s), %{customdata[1]} cells"
            "<br>%{customdata[2]:.0f}% of cells known<extra></extra>"
        ),
        row=1, col=1,
    )
    if partial.any():
        fig.add_scatter(
            x=dates[partial], y=observed[partial], name="Partial coverage", mode="markers",
            marker={"color": THRESHOLD, "size": 9, "line": {"color": SURFACE, "width": 2}},
            hoverinfo="skip", row=1, col=1,
        )
    if not full:
        fig.add_scatter(
            x=dates, y=100 * coverage, name="Known cells", mode="lines", showlegend=False,
            line={"color": TEMPERATURE, "width": 2, "shape": "hvh"},
            hovertemplate="%{y:.0f}% known<extra></extra>", row=2, col=1,
        )
        fig.update_yaxes(title_text="Known (%)", range=[-5, 105], tickvals=[0, 50, 100], row=2, col=1)
    year = np.datetime_as_string(dates[0], unit="Y")
    fig.update_layout(
        template=TEMPLATE, height=460, hovermode="x unified",
        title=f"Heatwave extent   ·   {year}",
    )
    fig.update_yaxes(tickformat=",g", title_text="Area (km²)", rangemode="tozero", row=1, col=1)
    fig.update_xaxes(hoverformat="%d %b %Y UTC")
    return fig


def _labels(layer, lon, lat):
    """Place each footprint number on the member cell nearest to its centroid."""
    xs, ys, text = [], [], []
    for component in np.unique(layer[layer > 0]):
        cells = np.argwhere(layer == component)
        y, x = cells[((cells - cells.mean(axis=0)) ** 2).sum(axis=1).argmin()]
        xs.append(lon[x])
        ys.append(lat[y])
        text.append(str(component))
    return xs, ys, text


def _reference_traces(data):
    """Keep the geography outside the animation frames."""
    def lines(parts, name, colour, width, dash):
        xy = [point for part in parts for point in [*part, (None, None)]]
        x, y = zip(*xy, strict=True)
        return go.Scatter(x=x, y=y, mode="lines", name=name, hoverinfo="skip",
                          showlegend=True, line={"color": colour, "width": width, "dash": dash})

    yield lines(data["boundaries"], "Province", "rgba(69,68,87,0.55)", 0.85, "5px,4px")
    rivers = [part for river in data["rivers"].values() for part in river]
    yield lines(rivers, "River", RIVER, 1.25, "solid")
    cities = data["cities"]
    lon, lat = zip(*cities.values(), strict=True)
    yield go.Scatter(
        x=lon, y=lat, name="Cities", mode="markers+text", showlegend=False, hoverinfo="skip",
        marker={"size": [8 if c == "Milano" else 6 for c in cities], "color": INK,
                "line": {"color": "white", "width": 1.2}},
        text=[f"<b>{c}</b>" if c == "Milano" else c for c in cities], textposition="top right",
        textfont={"size": 12, "color": INK, "shadow": "0 0 2px white, 0 0 3px white, 0 0 4px white"},
    )


def footprints(case):
    """Temperature excess map with footprint outlines and a day slider.

    The slider starts on the peak day used by the static report. Grey cells are
    unknown. Hover a cell for its temperature, threshold and footprint number.
    """
    events, ids = case.events, case.ids.values
    lat, lon = events.lat.values, events.lon.values
    lat_edges, lon_edges = cell_edges(lat), cell_edges(lon)
    tx, p90 = events.tx_c.values, events.p90_c.values
    # Recompute excess_c from its v1 definition so the map matches the hover values.
    excess = np.where(events.heatwave_flag.values == -1, np.nan, tx - p90)
    days = np.datetime_as_string(case.dates, unit="D")
    reference = milan_reference(lon_edges, lat_edges)

    ceiling = max(1.0, float(np.nan_to_num(case.area).max()))

    def traces(i):
        layer = ids[i]
        status = np.where(layer > 0, "footprint " + layer.astype(str),
                          np.where(layer == 0, "background", "unknown"))
        heat = go.Heatmap(
            x=lon_edges, y=lat_edges, z=excess[i], zmin=-LIMIT, zmax=LIMIT, zmid=0,
            colorscale=EXCESS_SCALE, zsmooth=False, hoverongaps=False,
            colorbar={"len": 0.79 if reference else 1, "y": 0.60 if reference else 0.5,
                      "title": {"text": "Tmax − P90 (°C)"}, "thickness": 16, "outlinewidth": 0,
                      "tickvals": list(range(-LIMIT, LIMIT + 1)),
                      "ticktext": ["≤−4", "−3", "−2", "−1", "0", "1", "2", "3", "≥4"]},
            customdata=np.dstack([tx[i].astype(object), p90[i], status]),
            hovertemplate=(
                "%{customdata[2]}<br>Max %{customdata[0]:.1f} °C · P90 %{customdata[1]:.1f} °C"
                "<br>Excess %{z:+.1f} °C<extra></extra>"
            ),
        )
        unknown = go.Heatmap(
            x=lon_edges, y=lat_edges, z=np.where(layer == -1, 1.0, np.nan), showscale=False,
            colorscale=[[0, UNKNOWN], [1, UNKNOWN]], zsmooth=False, hoverongaps=False,
            hovertemplate="unknown<extra></extra>",
        )
        xs, ys = _outline(layer, lon_edges, lat_edges)
        edge = go.Scatter(
            x=xs or [None], y=ys or [None], mode="lines", hoverinfo="skip",
            name="Footprint", showlegend=bool(reference),
            line={"color": INK, "width": 2},
        )
        if reference:
            cursor = go.Scatter(x=[i, i], y=[0, ceiling], xaxis="x2", yaxis="y2", mode="lines",
                                line={"color": HEATWAVE, "width": 2.5}, showlegend=False,
                                hoverinfo="skip")
            return [unknown, heat, edge, cursor]
        lx, ly, text = _labels(layer, lon, lat)
        tags = go.Scatter(
            x=lx or [None], y=ly or [None], text=text, mode="markers+text", hoverinfo="skip",
            marker={"size": 18, "color": "white", "opacity": 0.9},
            showlegend=False, textfont={"color": INK, "size": 12, "weight": "bold"},
        )
        return [unknown, heat, edge, tags]

    def caption(i):
        if not np.isfinite(case.area[i]):
            return f"{days[i]} UTC · all cells unknown"
        note = f" · {case.coverage[i]:.1%} known" if case.coverage[i] < 1 else ""
        return f"{days[i]} UTC · {case.area[i]:,.1f} km²{note}"

    observed = np.nan_to_num(case.area, nan=0.0)
    # The time axis increases, so argmax uses the earliest day in a tie.
    start = int(observed.argmax()) if (observed > 0).any() else 0
    fig = go.Figure(
        data=traces(start),
        frames=[go.Frame(data=traces(i), name=days[i], layout={"title.text": caption(i)})
                for i in range(len(days))],
    )
    if reference:
        fig.add_traces(list(_reference_traces(reference)))
        fig.add_bar(x=np.arange(len(days)), y=case.area,
                    xaxis="x2", yaxis="y2", marker_color=AREA, opacity=0.65,
                    customdata=days.tolist(),
                    hovertemplate="%{customdata} · %{y:,.0f} km²<extra></extra>",
                    showlegend=False)
        fig.update_layout(
            yaxis_domain=[0.16, 1],
            xaxis2={"anchor": "y2", "range": [-0.5, len(days) - 0.5], "visible": False, "fixedrange": True},
            yaxis2={"anchor": "x2", "range": [0, 1.04 * ceiling], "domain": [0, 0.09], "visible": False, "fixedrange": True},
        )
    steps = [
        {"label": days[i][5:], "method": "animate",
         "args": [[days[i]], {"mode": "immediate", "frame": {"duration": 0, "redraw": True},
                              "transition": {"duration": 0}}]}
        for i in range(len(days))
    ]
    fig.update_layout(
        template=TEMPLATE, height=750 if reference else 660, title=caption(start), margin={"t": 76, "b": 58},
        xaxis={"ticksuffix": "°E" if lon.min() >= 0 else "°", "title": None if lon.min() >= 0 else "Longitude", "range": [lon_edges[0], lon_edges[-1]],
               "showgrid": False, "constrain": "domain"},
        yaxis={"ticksuffix": "°N" if lat.min() >= 0 else "°", "title": None if lat.min() >= 0 else "Latitude", "range": [lat_edges[0], lat_edges[-1]], "showgrid": False,
               "scaleanchor": "x", "scaleratio": map_aspect(lat), "constrain": "domain"},
        sliders=[{"active": start, "steps": steps, "currentvalue": {"visible": False},
                  "pad": {"t": 4 if reference else 36}, "len": 1, "x": 0}],
        updatemenus=[{
            "type": "buttons", "direction": "left", "showactive": False, "x": 1, "y": 1.03,
            "xanchor": "right", "yanchor": "bottom",
            "buttons": [
                {"label": "↤", "method": "animate", "args": steps[0]["args"]},
                {"label": "▶", "method": "animate",
                 "args": [None, {"frame": {"duration": 420, "redraw": True}, "fromcurrent": True, "transition": {"duration": 0}}]},
                {"label": "❚❚", "method": "animate",
                 "args": [[None], {"mode": "immediate", "frame": {"duration": 0, "redraw": False}}]},
            ],
        }],
        annotations=[] if reference else [{
            "text": "□ Footprint" + ("   ■ No data" if (ids == -1).any() else ""), "showarrow": False,
            "xref": "paper", "yref": "paper", "x": 0, "y": 1.0, "yanchor": "bottom",
            "font": {"size": 12, "color": MUTED},
        }],
    )
    if reference:
        fig.update_layout(legend={"font": {"size": 11}, "y": 1.005, "itemclick": False,
                                  "itemdoubleclick": False})
        fig.add_annotation(text="Istat 2022<br>Natural Earth<br>GeoNames", x=1.04, y=0.18,
                           xref="paper", yref="paper", xanchor="left", yanchor="top", align="left",
                           font={"color": MUTED, "size": 10}, showarrow=False)
    return fig


def figures(run_dir=DEFAULT_CASE, *, latitude=45.5, longitude=9.2):
    """Read a v1 case and return named interactive figures."""
    case = load_case(run_dir)
    return {
        "temperature": temperature(case, latitude, longitude),
        "area": area(case),
        "footprints": footprints(case),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Write the interactive report as HTML pages.")
    parser.add_argument("--run-dir", type=Path, default=DEFAULT_CASE)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--offline", action="store_true",
        help="embed plotly.js (about 4 MB per page) instead of loading it from a CDN",
    )
    args = parser.parse_args(argv)
    try:
        plots = figures(args.run_dir)
    except (AssertionError, KeyError, OSError, ValueError) as error:
        parser.exit(1, f"Interactive report: {error}\n")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name, fig in plots.items():
        output = args.output_dir / f"{name}.html"
        playback = None
        if name == "footprints":
            fig.layout.height = None
            for button in fig.layout.updatemenus[0].buttons:
                button.execute = False
            playback = files("heatwave").joinpath("playback.js").read_text(encoding="utf-8")
        chart = fig.to_html(include_plotlyjs=True if args.offline else "cdn", full_html=False,
                            default_height="100vh", auto_play=False, config=CONFIG, post_script=playback)
        output.write_text(
            '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
            f'<title>Heatwave · {name}</title>'
            '<style>body{margin:0 auto;max-width:1100px}</style>' + chart, encoding="utf-8",
        )
        print(output)


if __name__ == "__main__":
    main()
