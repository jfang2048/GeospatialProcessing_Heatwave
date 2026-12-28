"""Render the temperature, area and footprint figures for a completed case."""

import argparse
import csv
from dataclasses import dataclass
from datetime import UTC
from pathlib import Path

import matplotlib
import matplotlib.dates as mdates
import matplotlib.patheffects as effects
import matplotlib.pyplot as plt
import numpy as np
import xarray as xr
from matplotlib.collections import LineCollection
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import MaxNLocator

from heatwave._handoff import validate_grid
from heatwave._style import (
    AREA,
    BOUNDARY,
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
    scale_bar,
)
from heatwave.footprints.summarize import cell_areas_km2, cell_edges

DEFAULT_CASE = Path("data/processed/milan")
DEFAULT_OUTPUT = Path("reports/milan")


def _daily_area(flag, labels, summary_path):
    """Return the observed area and fraction of known cells for every day."""
    weights = cell_areas_km2(flag.lat, flag.lon, labels.attrs["earth_radius_km"])
    observed = ((flag.values == 1) * weights).sum(axis=(1, 2))

    dates = np.datetime_as_string(flag.time.values, unit="D")
    totals = dict.fromkeys(dates, 0.0)
    with summary_path.open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            if row["date"] not in totals:
                raise ValueError("Footprint CSV contains dates outside the raster.")
            totals[row["date"]] += float(row["area_km2"])
    if not np.allclose(observed, list(totals.values()), rtol=1e-5, atol=1e-6):
        raise ValueError("Daily footprint CSV areas disagree with the heatwave raster.")

    coverage = (flag.values != -1).mean(axis=(1, 2))
    return np.where(coverage > 0, observed, np.nan), coverage


def _timeline(ax, dates, ylabel):
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, pad=6, labelsize=8, colors=MUTED)
    ax.set_ylabel(ylabel, fontsize=9, color=INK)
    ax.set_axisbelow(True)
    ax.grid(axis="y", color=GRID, lw=0.6)
    ax.set_xlim(dates[0] - np.timedelta64(12, "h"), dates[-1] + np.timedelta64(12, "h"))
    ax.xaxis.set_major_locator(mdates.DayLocator(bymonthday=[1, 15]) if len(dates) > 31
                               else mdates.AutoDateLocator(minticks=3, maxticks=7, interval_multiples=True))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b", tz=UTC))


def _temperature(events, latitude, longitude):
    cell = events.sel(lat=latitude, lon=longitude, method="nearest")
    dates = cell.time.values
    hot = cell.heatwave_flag.values == 1
    year = np.datetime_as_string(dates[0], unit="Y")
    fig, ax = plt.subplots(figsize=(7.1, 2.85), layout="constrained")
    _timeline(ax, dates, "Temperature (°C)")
    ax.plot(dates, cell.tx_c, color=TEMPERATURE, lw=1.35, label="Daily maximum")
    ax.plot(dates, cell.p90_c, "--", color=THRESHOLD, lw=1.15, label="Local P90")
    ax.scatter(dates[hot], cell.tx_c.values[hot], s=15, color=HEATWAVE, zorder=3,
               edgecolor="white", linewidth=0.45, label="Heatwave")
    half = np.timedelta64(12, "h")
    for day in dates[hot]:
        ax.axvspan(day - half, day + half, color=HEATWAVE, alpha=0.09, lw=0)
    ax.set_title(f"{cell.lat.item():.2f}°N  {cell.lon.item():.2f}°E   ·   {year}",
                 loc="left", fontsize=10, color=INK, weight="bold", pad=12)
    ax.legend(loc="lower right", bbox_to_anchor=(1, 1.02), ncol=3, frameon=False,
              fontsize=8, handlelength=1.6, columnspacing=1.1, borderaxespad=0)
    return fig


def _area(dates, area, coverage):
    partial = (coverage > 0) & (coverage < 1)
    if np.all(coverage == 1):
        fig, ax = plt.subplots(figsize=(7.1, 2.65), layout="constrained")
    else:
        fig, (ax, cov) = plt.subplots(
            2, 1, sharex=True, figsize=(7.1, 3.45), height_ratios=[4, 1], layout="constrained",
        )
        _timeline(cov, dates, "Known (%)")
        cov.step(dates, 100 * coverage, where="mid", color=TEMPERATURE, lw=1.2)
        cov.set(ylim=(-5, 105), yticks=[0, 100])
    _timeline(ax, dates, "Area (km²)")
    ax.step(dates, area, where="mid", color=AREA, lw=1.15)
    ax.bar(dates, area, width=np.timedelta64(1, "D"), color=AREA, alpha=0.22, linewidth=0)
    ax.set_ylim(bottom=0, top=max(1, ax.get_ylim()[1]))
    if ax.get_ylim()[1] >= 10:
        ax.yaxis.set_major_formatter("{x:,.0f}")
    if partial.any():
        ax.scatter(dates[partial], area[partial], color=THRESHOLD, s=22,
                   label="Partial coverage", zorder=3)
        ax.legend(loc="lower right", bbox_to_anchor=(1, 1), frameon=False, fontsize=8)
    year = np.datetime_as_string(dates[0], unit="Y")
    ax.set_title(f"Heatwave extent   ·   {year}", loc="left", fontsize=10,
                 color=INK, weight="bold", pad=10)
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


def _reference(ax, data):
    """Draw the generalized linework under the day-specific perimeter."""
    ax.add_collection(LineCollection(data["boundaries"], colors=BOUNDARY, linewidths=0.48,
                                     linestyles=(0, (3, 2)), alpha=0.62, zorder=1.2))
    rivers = [part for river in data["rivers"].values() for part in river]
    ax.add_collection(LineCollection(rivers, colors=RIVER, linewidths=0.8, alpha=0.8, zorder=1.4))
    for city, (lon, lat) in data["cities"].items():
        major = city == "Milano"
        ax.scatter(lon, lat, s=17 if major else 9, c=INK, edgecolors="white", lw=0.7, zorder=4)
        ax.annotate(city, (lon, lat), xytext=(4, 2), textcoords="offset points", color=INK,
                    fontsize=8 if major else 7, weight="bold" if major else "normal",
                    path_effects=[effects.withStroke(linewidth=1.8, foreground="white", alpha=0.85)],
                    zorder=5)


def _peak(events, ids, area, coverage, source, date=None):
    """Map a selected day, defaulting to the earliest peak in affected area."""
    if date is None and not (area > 0).any():
        fig, ax = plt.subplots(figsize=(7.1, 5.2))
        message = "No qualifying cells on observed days." if coverage.any() else "All cells are unknown."
        ax.text(0.5, 0.5, message, transform=ax.transAxes, ha="center", va="center")
        ax.set_axis_off()
        fig.suptitle("Peak daily footprints")
        return fig

    # The time axis increases, so argmax uses the earliest day in a tie.
    if date is None:
        peak = int(np.nanargmax(area))
    else:
        matches = np.flatnonzero(ids.time.values == np.datetime64(date, "D"))
        if not matches.size:
            raise ValueError(f"{date} is outside the case dates")
        peak = int(matches[0])
    fig = plt.figure(figsize=(7.1, 5.2))
    ax = fig.add_axes((0.105, 0.16, 0.65, 0.75))
    layer = ids.isel(time=peak).values
    components = np.unique(layer[layer > 0])
    lon_edges, lat_edges = cell_edges(ids.lon.values), cell_edges(ids.lat.values)
    day_events = events.isel(time=peak)
    excess = np.ma.masked_where(layer == -1, day_events.tx_c.values - day_events.p90_c.values)
    cmap = LinearSegmentedColormap.from_list("excess", EXCESS_SCALE, N=513)
    cmap = cmap.with_extremes(bad=UNKNOWN)
    mesh = ax.pcolormesh(lon_edges, lat_edges, excess, cmap=cmap, vmin=-LIMIT, vmax=LIMIT,
                         shading="flat", edgecolors="face", linewidth=0.08)
    ax.set_aspect(map_aspect(ids.lat.values))
    ax.set_xlim(lon_edges[0], lon_edges[-1])
    ax.set_ylim(lat_edges[0], lat_edges[-1])
    ax.spines[:].set_color(MUTED)
    ax.tick_params(colors=MUTED, labelsize=8, width=0.6, length=3)
    for axis, hemispheres in [(ax.xaxis, "WE"), (ax.yaxis, "SN")]:
        axis.set_major_locator(MaxNLocator(nbins=6, steps=[1, 2, 5, 10]))
        axis.set_major_formatter(
            lambda x, pos, h=hemispheres: f"{abs(x):g}°{h[int(x > 0)]}" if x else "0°"
        )
    ax.plot(*_outline(layer, lon_edges, lat_edges), color=INK, lw=1.3, clip_on=False)
    reference = milan_reference(lon_edges, lat_edges)
    if reference:
        _reference(ax, reference)
    elif len(components) > 1:
        for component in components:
            cells = np.argwhere(layer == component)
            y, x = cells[((cells - cells.mean(axis=0)) ** 2).sum(axis=1).argmin()]
            ax.text(ids.lon.values[x], ids.lat.values[y], str(component), ha="center",
                    va="center", color=INK, fontsize=7, weight="bold",
                    bbox={"boxstyle": "circle,pad=0.18", "fc": "white", "ec": "none", "alpha": 0.88})
    day = np.datetime_as_string(ids.time.values[peak], unit="D")
    extent = f"{area[peak]:,.1f} km²" if coverage[peak] else "No data"
    if 0 < coverage[peak] < 1:
        extent += f"  ({coverage[peak]:.0%} known)"
    ax.set_title(f"{day} UTC   ·   {extent}", color=INK, fontsize=11, weight="bold", pad=11)
    key = fig.add_axes((0.815, 0.36, 0.024, 0.44))
    bar = fig.colorbar(mesh, cax=key, extend="both", ticks=range(-LIMIT, LIMIT + 1))
    bar.outline.set_visible(False)
    key.tick_params(labelsize=8, colors=INK, length=2, width=0.5)
    key.set_title("Tmax − P90 (°C)", color=INK, fontsize=8, pad=14)
    handles = [Patch(fc="none", ec=INK, lw=1.3, label="Footprint")]
    if reference:
        handles.extend([Line2D([], [], color=BOUNDARY, lw=0.6, ls="--", label="Province"),
                        Line2D([], [], color=RIVER, lw=0.9, label="River")])
    if np.any(layer == -1):
        handles.append(Patch(fc=UNKNOWN, label="No data"))
    fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.79, 0.34),
               frameon=False, fontsize=8, handlelength=1.3, labelcolor=INK)
    # North is up. Keep marginal elements outside the measured grid.
    key.annotate("", xy=(0.5, -0.62), xytext=(0.5, -0.83), xycoords="axes fraction",
                 arrowprops={"arrowstyle": "-|>", "color": INK, "lw": 1.2}, annotation_clip=False)
    key.text(0.5, -0.61, "N", transform=key.transAxes, ha="center", fontsize=8, color=INK)
    km, fraction = scale_bar(np.ptp(lon_edges), ids.lat.values)
    for part, colour in enumerate([INK, "white"]):
        ax.add_patch(plt.Rectangle((part * fraction / 2, -0.13), fraction / 2, 0.012,
                     transform=ax.transAxes, fc=colour, ec=INK, lw=0.65, clip_on=False))
    ax.text(fraction + 0.02, -0.124, f"{km:g} km", transform=ax.transAxes,
            va="center", color=INK, fontsize=8)
    if reference:
        fig.text(0.755, 0.033, "Istat 2022   ·   Natural Earth   ·   GeoNames",
                 ha="right", color=MUTED, fontsize=6.5)
    fig.text(0.755, 0.067, f"{source.split(',')[0]}   ·   WGS 84",
            ha="right", va="center", color=MUTED, fontsize=7)
    return fig


@dataclass(frozen=True)
class Case:
    """Checked report inputs shared by the static and interactive figures."""

    events: xr.Dataset
    ids: xr.DataArray
    area: np.ndarray
    coverage: np.ndarray
    source: str

    @property
    def dates(self):
        return self.events.time.values


def load_case(run_dir=DEFAULT_CASE):
    """Read a v1 case, check that its files belong together and return daily totals.

    The area is the observed footprint area in km² for each day. Days without any
    known cell are NaN, so plots show a gap rather than a false zero.
    """
    run_dir = Path(run_dir)
    target = xr.load_dataset(run_dir / "target.nc")
    events = xr.load_dataset(run_dir / "events.nc")
    labels = xr.load_dataset(run_dir / "footprints.nc")
    for dataset in (target, events, labels):
        validate_grid(dataset)
    # Compare the displayed temperature to the input rather than combining different runs.
    xr.testing.assert_equal(events.tx_c, target.tx_c.sel(time=events.time))
    flag, ids = xr.align(events.heatwave_flag, labels.footprint_id, join="exact")
    if not np.array_equal(np.sign(ids.values), flag.values):
        raise ValueError("Footprint labels disagree with heatwave flags.")
    area, coverage = _daily_area(flag, labels, run_dir / "footprints.csv")
    return Case(events, ids, area, coverage, target.attrs["source"])


def figures(run_dir=DEFAULT_CASE, *, latitude=45.5, longitude=9.2, date=None):
    """Read a v1 case and return named figures for the selected grid cell and full area."""
    case = load_case(run_dir)
    footprint = _peak(case.events, case.ids, case.area, case.coverage, case.source, date)
    return {
        "temperature": _temperature(case.events, latitude, longitude),
        "area": _area(case.dates, case.area, case.coverage),
        "footprints": footprint,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, default=DEFAULT_CASE)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--date", help="Map a UTC day (YYYY-MM-DD) instead of the earliest peak")
    parser.add_argument("--format", choices=["png", "pdf"], default="png")
    args = parser.parse_args(argv)
    matplotlib.use("Agg")
    try:
        plots = figures(args.run_dir, date=args.date)
        args.output_dir.mkdir(parents=True, exist_ok=True)
        for name, fig in plots.items():
            output = args.output_dir / f"{name}.{args.format}"
            with matplotlib.rc_context({"pdf.fonttype": 42}):
                fig.savefig(output, dpi=300)
            plt.close(fig)
            print(output)
    except (AssertionError, KeyError, OSError, ValueError) as error:
        parser.exit(1, f"Report: {error}\n")


if __name__ == "__main__":
    main()
