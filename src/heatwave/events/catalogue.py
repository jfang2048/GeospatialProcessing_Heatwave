"""Link overlapping daily heatwave regions into events across a summer."""

import argparse
import csv
import sys
from pathlib import Path
from typing import NamedTuple

import numpy as np
import xarray as xr
from scipy import ndimage

from heatwave._handoff import add_crs, publish_outputs
from heatwave.footprints.summarize import (
    DIMS,
    EARTH_RADIUS_KM,
    cell_areas_km2,
    validate_events,
)


class EventRow(NamedTuple):
    """One event in catalogue.csv, with inclusive UTC dates."""

    event_id: int
    start: str
    end: str
    duration_days: int
    cell_count: int
    cell_days: int
    max_area_km2: float
    max_area_date: str
    peak_excess_c: float
    peak_date: str
    mean_excess_c: float
    touches_grid_edge: bool
    touches_season_edge: bool


def _event_row(event_id, box, ids, dates, areas, excess):
    """Measure only this event, even when another event shares its bounding box."""
    time, lat, lon = box
    mask = ids[box] == event_id
    day, y, x = np.nonzero(mask)
    daily_area = np.bincount(day, weights=areas[lat, lon][y, x])
    # Equal-width longitude cells can differ slightly after conversion to radians.
    largest = daily_area.max()
    area_day = np.argmax(np.isclose(daily_area, largest, rtol=1e-12, atol=0))
    values = excess[box][mask]
    # Both nonzero and boolean indexing visit cell-days in chronological order.
    peak = values.argmax()
    return EventRow(
        event_id=event_id,
        start=dates[time.start],
        end=dates[time.stop - 1],
        duration_days=time.stop - time.start,
        cell_count=int(mask.any(axis=0).sum()),
        cell_days=values.size,
        max_area_km2=float(largest),
        max_area_date=dates[time.start + area_day],
        peak_excess_c=float(values[peak]),
        peak_date=dates[time.start + day[peak]],
        mean_excess_c=float(values.mean(dtype=np.float64)),
        touches_grid_edge=(lat.start == 0 or lat.stop == ids.shape[1]
                           or lon.start == 0 or lon.stop == ids.shape[2]),
        touches_season_edge=time.start == 0 or time.stop == ids.shape[0],
    )


def label_events(events: xr.Dataset) -> tuple[xr.Dataset, list[EventRow]]:
    """Group hot cell-days by shared spatial edges and same-cell daily overlap.

    Args:
        events: A v1 xarray Dataset for one complete June–August season.

    Returns:
        labels: Georeferenced event_id raster on the input grid.
        rows: Events ordered by start date, then first latitude and longitude.

    Raises:
        ValueError: If the Events cube violates the v1 file contract.
    """
    validate_events(events)
    flags = events.heatwave_flag.values
    # In (time, lat, lon) order, the first cell of each component determines
    # its ID. Labelling the whole season also joins branches that merge later.
    hot = np.ascontiguousarray(flags == 1)
    neighbours = ndimage.generate_binary_structure(3, 1)
    ids, count = ndimage.label(hot, structure=neighbours, output=np.int32)
    dates = np.datetime_as_string(events.time.values, unit="D")
    areas = cell_areas_km2(events.lat, events.lon)
    excess = events.excess_c.values
    rows = [
        _event_row(event_id, box, ids, dates, areas, excess)
        for event_id, box in enumerate(ndimage.find_objects(ids, max_label=count), start=1)
    ]
    ids[flags == -1] = -1
    labels = xr.Dataset(
        {"event_id": (DIMS, ids)},
        coords={name: events.coords[name] for name in DIMS},
        attrs={"contract_version": "1", "connectivity": 6, "earth_radius_km": EARTH_RADIUS_KM},
    )
    return add_crs(labels), rows


def catalogue(events_path: str | Path, labels_path: str | Path, summary_path: str | Path) -> None:
    """Write seasonal event labels and a summary table to two fresh paths.

    Args:
        events_path: Input v1 Events NetCDF.
        labels_path: Destination for the event_id NetCDF.
        summary_path: Destination for the UTF-8 CSV with one row per event.

    Raises:
        ValueError: If paths overlap or the input is invalid.
        FileExistsError: If an output already exists.
    """
    paths = (events_path, labels_path, summary_path)
    if len({Path(path).resolve() for path in paths}) != len(paths):
        raise ValueError("events, labels and summary paths must be distinct")
    with xr.open_dataset(events_path) as events:
        labels, rows = label_events(events)
        with publish_outputs((labels_path, summary_path)) as (label_temp, summary_temp):
            labels.to_netcdf(label_temp, engine="scipy", encoding={"event_id": {"_FillValue": None}})
            with summary_temp.open("w", encoding="utf-8", newline="") as file:
                writer = csv.writer(file, lineterminator="\n")
                writer.writerow(EventRow._fields)
                writer.writerows(rows)


def main(argv: list[str] | None = None) -> int:
    """Run the catalogue command.

    Args:
        argv: Command-line arguments, defaulting to the process arguments.

    Returns:
        Zero on success or one on a processing error.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--events", required=True, type=Path, help="v1 daily Events NetCDF")
    parser.add_argument("--labels-out", required=True, type=Path, help="new seasonal label NetCDF")
    parser.add_argument("--summary-out", required=True, type=Path, help="new event summary CSV")
    args = parser.parse_args(argv)
    try:
        catalogue(args.events, args.labels_out, args.summary_out)
    except (OSError, RuntimeError, ValueError, TypeError, KeyError) as exc:
        print(f"{args.events}: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
