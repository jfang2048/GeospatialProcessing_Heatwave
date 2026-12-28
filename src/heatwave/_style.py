"""Shared report colours and geometry for regular geographic grids."""

import json
from importlib.resources import files

import numpy as np

from heatwave.footprints.summarize import EARTH_RADIUS_KM

INK = "#162e40"
MUTED = "#506779"
GRID = "#dce5e8"
TEMPERATURE = "#145779"
THRESHOLD = "#8c5a27"
HEATWAVE = "#bd3526"
AREA = "#087c78"
UNKNOWN = "#92979c"
RIVER = "#277b9d"
BOUNDARY = "#454457"

# Fixed saturation across dates. Both legends mark the open ends.
LIMIT = 4
EXCESS_SCALE = [
    (i / 16, colour) for i, colour in enumerate((
        "#133964", "#194f80", "#236a9a", "#3687ab", "#57a4bc", "#82bfcc",
        "#aed8dc", "#d4e9e7", "#faf8ed", "#fee6ac", "#fdc578", "#f99c54",
        "#ed6a3d", "#d04432", "#ac252f", "#841d32", "#5a102b",
    ))
]


def map_aspect(lat):
    """Equirectangular view with true scale at the central parallel."""
    return 1 / np.cos(np.deg2rad(np.mean(lat)))


def scale_bar(width_deg, lat):
    """Length in km and fraction of map width at the central parallel."""
    width = EARTH_RADIUS_KM * np.deg2rad(width_deg) / map_aspect(lat)
    step = 10 ** np.floor(np.log10(width / 4))
    length = max(x * step for x in (1, 2, 5) if x * step <= width / 4)
    return length, length / width


def milan_reference(lon_edges, lat_edges):
    """Use the offline reference layers only for the extent they cover."""
    bounds = [lon_edges[0], lat_edges[0], lon_edges[-1], lat_edges[-1]]
    data = json.loads(files("heatwave").joinpath("milan.json").read_text(encoding="utf-8"))
    if np.allclose(bounds, data["bounds"], atol=1e-5, rtol=0):
        return data
    return None
