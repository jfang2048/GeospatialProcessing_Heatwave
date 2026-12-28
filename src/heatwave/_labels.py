"""File and command-line interface for daily footprints and seasonal events."""

import argparse
import csv
import sys
from pathlib import Path

import xarray as xr

from heatwave._handoff import publish_outputs


def write_labels(events_path, labels_path, summary_path, *, compute, id_field, columns):
    """Compute one label raster and publish it together with its summary."""
    paths = (events_path, labels_path, summary_path)
    if len({Path(path).resolve() for path in paths}) != len(paths):
        raise ValueError("events, labels and summary paths must be distinct")
    with xr.open_dataset(events_path) as events:
        labels, rows = compute(events)
        with publish_outputs((labels_path, summary_path)) as (raster, table):
            labels.to_netcdf(raster, engine="scipy", encoding={id_field: {"_FillValue": None}})
            with table.open("w", encoding="utf-8", newline="") as file:
                writer = csv.writer(file, lineterminator="\n")
                writer.writerow(columns)
                writer.writerows(rows)


def label_command(run, description, argv):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--events", required=True, type=Path, help="v1 daily Events NetCDF")
    parser.add_argument("--labels-out", required=True, type=Path, help="new label NetCDF")
    parser.add_argument("--summary-out", required=True, type=Path, help="new summary CSV")
    args = parser.parse_args(argv)
    try:
        run(args.events, args.labels_out, args.summary_out)
    except (OSError, RuntimeError, ValueError, TypeError, KeyError) as exc:
        print(f"{args.events}: {exc}", file=sys.stderr)
        return 1
    return 0
