"""Interactive Plotly versions of the report figures for Jupyter and HTML pages.

Every figure reads the same checked case as :mod:`heatwave.report`, so a value seen
on hover is the value used by the static figures. Install the optional extra with
``python -m pip install -e '.[interactive]'``.
"""

import argparse
from pathlib import Path

import numpy as np
import plotly.graph_objects as go
import plotly.io as pio
from plotly.subplots import make_subplots

from heatwave.footprints.summarize import cell_edges
from heatwave.report import DEFAULT_CASE, DEFAULT_OUTPUT, load_case

# Heat ramp shared by the docs site, the notebook and the exported pages.
INK = "#1f2430"
MUTED = "#5d6472"
GRID = "#e7e2dc"
SURFACE = "#fffdfa"
TEMPERATURE = "#1d5c80"
THRESHOLD = "#b7741a"
HEATWAVE = "#c2412d"
AREA = "#d9572b"
COVERAGE = "#3e6a80"
UNKNOWN = "#8a8f98"
# Diverging excess scale: cool blue, neutral grey at 0 °C, heat red.
EXCESS_SCALE = [
    [0.0, "#2c6e9b"], [0.25, "#8fb8d4"], [0.5, "#efeae4"], [0.75, "#f2a072"], [1.0, "#a8261c"],
]

pio.templates["heatwave"] = go.layout.Template(
    layout=go.Layout(
        font={"family": "Inter, 'Segoe UI', Roboto, sans-serif", "size": 13, "color": INK},
        title={"font": {"size": 17}, "x": 0.01, "xanchor": "left"},
        paper_bgcolor=SURFACE,
        plot_bgcolor=SURFACE,
        colorway=[TEMPERATURE, THRESHOLD, HEATWAVE, COVERAGE],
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
    """Observed affected area per day above the share of cells with data."""
    dates, observed, coverage = case.dates, case.area, case.coverage
    partial = (coverage > 0) & (coverage < 1)
    ids = case.ids.values
    counts = [len(np.unique(day[day > 0])) for day in ids]
    cells = (ids > 0).sum(axis=(1, 2))
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.75, 0.25], vertical_spacing=0.06)
    fig.add_scatter(
        x=dates, y=observed, name="Observed affected area", mode="lines", fill="tozeroy",
        line={"color": AREA, "width": 2, "shape": "hvh"}, fillcolor="rgba(217,87,43,0.18)",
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
    fig.add_scatter(
        x=dates, y=100 * coverage, name="Known cells", mode="lines", showlegend=False,
        line={"color": COVERAGE, "width": 2, "shape": "hvh"},
        hovertemplate="%{y:.0f}% known<extra></extra>", row=2, col=1,
    )
    year = np.datetime_as_string(dates[0], unit="Y")
    fig.update_layout(
        template=TEMPLATE, height=460, hovermode="x unified",
        title=f"{year} daily heatwave area", xaxis2_hoverformat="%d %b %Y UTC",
    )
    fig.update_yaxes(title_text="Area (km²)", rangemode="tozero", row=1, col=1)
    fig.update_yaxes(title_text="Known (%)", range=[-5, 105], tickvals=[0, 50, 100], row=2, col=1)
    return fig


def _outline(layer, lon_edges, lat_edges):
    """Line segments on every cell edge that separates a footprint from anything else."""
    xs, ys = [], []
    rows, cols = layer.shape
    for y, x in np.argwhere(layer > 0):
        here = layer[y, x]
        for dy, dx, segment in (
            (-1, 0, ((x, y), (x + 1, y))), (1, 0, ((x, y + 1), (x + 1, y + 1))),
            (0, -1, ((x, y), (x, y + 1))), (0, 1, ((x + 1, y), (x + 1, y + 1))),
        ):
            ny, nx = y + dy, x + dx
            if not (0 <= ny < rows and 0 <= nx < cols) or layer[ny, nx] != here:
                (x0, y0), (x1, y1) = segment
                xs += [lon_edges[x0], lon_edges[x1], None]
                ys += [lat_edges[y0], lat_edges[y1], None]
    return xs, ys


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
    # Saturate at the 99th percentile so one extreme cell does not wash out the map.
    limit = float(np.nanpercentile(np.abs(excess), 99)) if np.isfinite(excess).any() else 1.0
    limit = max(limit, 0.5)
    days = np.datetime_as_string(case.dates, unit="D")

    def traces(i):
        layer = ids[i]
        status = np.where(layer > 0, "footprint " + layer.astype(str),
                          np.where(layer == 0, "background", "unknown"))
        heat = go.Heatmap(
            x=lon_edges, y=lat_edges, z=excess[i], zmin=-limit, zmax=limit, zmid=0,
            colorscale=EXCESS_SCALE, xgap=1, ygap=1, hoverongaps=False,
            colorbar={"title": {"text": "Excess<br>(°C)"}, "thickness": 12, "outlinewidth": 0},
            customdata=np.dstack([tx[i], p90[i], status]),
            hovertemplate=(
                "%{customdata[2]}<br>Max %{customdata[0]:.1f} °C · P90 %{customdata[1]:.1f} °C"
                "<br>Excess %{z:+.1f} °C<extra></extra>"
            ),
        )
        unknown = go.Heatmap(
            x=lon_edges, y=lat_edges, z=np.where(layer == -1, 1.0, np.nan), showscale=False,
            colorscale=[[0, UNKNOWN], [1, UNKNOWN]], xgap=1, ygap=1, hoverongaps=False,
            hovertemplate="unknown<extra></extra>",
        )
        xs, ys = _outline(layer, lon_edges, lat_edges)
        edge = go.Scatter(
            x=xs or [None], y=ys or [None], mode="lines", hoverinfo="skip", showlegend=False,
            line={"color": INK, "width": 2},
        )
        lx, ly, text = _labels(layer, lon, lat)
        tags = go.Scatter(
            x=lx or [None], y=ly or [None], text=text, mode="text", hoverinfo="skip",
            showlegend=False, textfont={"color": INK, "size": 12, "weight": "bold"},
        )
        return [unknown, heat, edge, tags]

    def caption(i):
        if not np.isfinite(case.area[i]):
            return f"{days[i]} UTC · all cells unknown"
        return f"{days[i]} UTC · {case.area[i]:,.1f} km² observed · {case.coverage[i]:.1%} known"

    observed = np.nan_to_num(case.area, nan=0.0)
    # The time axis increases, so argmax uses the earliest day in a tie.
    start = int(observed.argmax()) if (observed > 0).any() else 0
    fig = go.Figure(
        data=traces(start),
        frames=[go.Frame(data=traces(i), name=days[i], layout={"title.text": caption(i)})
                for i in range(len(days))],
    )
    steps = [
        {"label": days[i][5:], "method": "animate",
         "args": [[days[i]], {"mode": "immediate", "frame": {"duration": 0, "redraw": True},
                              "transition": {"duration": 0}}]}
        for i in range(len(days))
    ]
    fig.update_layout(
        template=TEMPLATE, height=600, title=caption(start),
        xaxis={"title": "Longitude (°E)", "range": [lon_edges[0], lon_edges[-1]],
               "showgrid": False, "constrain": "domain"},
        yaxis={"title": "Latitude (°N)", "range": [lat_edges[0], lat_edges[-1]], "showgrid": False,
               "scaleanchor": "x", "scaleratio": 1 / np.cos(np.deg2rad(lat.mean()))},
        sliders=[{"active": start, "steps": steps, "currentvalue": {"prefix": "Day "},
                  "pad": {"t": 56}, "len": 1, "x": 0}],
        updatemenus=[{
            "type": "buttons", "direction": "left", "showactive": False, "x": 1, "y": 1.12,
            "xanchor": "right", "yanchor": "bottom",
            "buttons": [
                {"label": "▶", "method": "animate",
                 "args": [None, {"frame": {"duration": 250, "redraw": True}, "fromcurrent": True}]},
                {"label": "❚❚", "method": "animate",
                 "args": [[None], {"mode": "immediate", "frame": {"duration": 0, "redraw": False}}]},
            ],
        }],
        annotations=[{
            "text": f"Grey: unknown · outlined: footprints · {case.source}", "showarrow": False,
            "xref": "paper", "yref": "paper", "x": 0, "y": 1.0, "yanchor": "bottom",
            "font": {"size": 12, "color": MUTED},
        }],
    )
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
        fig.write_html(output, include_plotlyjs=True if args.offline else "cdn",
                       full_html=True, auto_play=False, config=CONFIG)
        print(output)


if __name__ == "__main__":
    main()
