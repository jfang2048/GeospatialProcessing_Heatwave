# Heatwave

`heatwave` detects heatwaves on temperature grids, measures their daily extent and links overlapping regions across days. The [Milan example](data/examples/milan/) includes ERA5-Land temperatures and the computed results. From June through August 2022, at least one grid cell experienced a heatwave on 42 of 92 days. The [48 daily footprints](data/examples/milan/footprints.csv) form [seven events](data/examples/milan/catalogue.csv). The longest lasted 14 days, from 13 to 26 July.

## Quick start

From the repository root with Python 3.12 or later, generate the offline demo.

```bash
python -m pip install -e '.[interactive]'
python -m heatwave.interactive --run-dir data/examples/milan --offline
```

Open `reports/milan/footprints.html` in a browser. Use **↤** to return to 1 June, **▶** to play and **❚❚** to pause. Drag the slider to compare dates. The bars show daily heatwave area. Hover over the grid for cell values.

### Print figures

```bash
python -m heatwave.report --run-dir data/examples/milan
```

Open `reports/milan/` for the three 300 dpi PNGs. Add `--format pdf` for vector figures. To map a specific day, add `--date 2022-07-17`.

| File | What to look for |
| --- | --- |
| `temperature.png` | Daily maximum temperature and local threshold at 45.5°N, 9.2°E |
| `area.png` | Total area affected each day within the study grid |
| `footprints.png` | 19 June 2022, the first day all 135 cells were affected (11,699 km²) |

Both maps show daily maximum minus local P90. Blue falls below the threshold and red exceeds it. Colours saturate at ±4 °C. Outlines mark qualifying heatwaves. The scale bar applies at the central latitude.

To save a single figure from Python, select it by name.

```python
from heatwave.report import figures

plots = figures("data/examples/milan")
plots["footprints"].savefig("peak-day.png")
```

For Jupyter, create the environment from [environment.yml](environment.yml), install the package with `python -m pip install -e .` and open the [Milan notebook](notebooks/01_case.ipynb).

## Workflow

```mermaid
flowchart TD
    A["Ingest · heatwave.ingest.arco"] -->|"baseline.nc + target.nc"| B["Detect heatwaves · heatwave.events.detect"]
    B -->|"events.nc"| C["Summarize footprints · heatwave.footprints.summarize"]
    B -->|"events.nc"| E["Track seasonal events · heatwave.events.catalogue"]
    C -->|"footprints.nc + footprints.csv"| D["Plot results · heatwave.report"]
    A -->|"target.nc"| D
    B -->|"events.nc"| D
```

[File formats and methods](#file-formats-and-methods) · [Python source](src/heatwave/) · [Small worked example](notebooks/00_fixture.ipynb)

<details>
<summary>Rebuild the Milan case from ERA5-Land</summary>

To recompute the results locally, copy `baseline.nc` and `target.nc` from [the example](data/examples/milan/) into a fresh `data/processed/milan/` directory. Install the dependencies below, skip `heatwave.ingest.arco` and start with `heatwave.ingest.check`.

To fetch the temperatures again, save your [CDS key](https://cds.climate.copernicus.eu/how-to-api) in `~/.cdsapirc` or set `CDSAPI_KEY`. Run the full sequence below. ARCO reads hourly temperatures and writes both daily input files to `data/processed/milan/`.

```bash
python -m pip install -e '.[arco,report]'
python -m heatwave.ingest.arco
python -m heatwave.ingest.check
case_dir=data/processed/milan
python -m heatwave.events.detect --baseline "$case_dir/baseline.nc" --target "$case_dir/target.nc" --out "$case_dir/events.nc"
python -m heatwave.footprints.summarize --events "$case_dir/events.nc" --labels-out "$case_dir/footprints.nc" --summary-out "$case_dir/footprints.csv"
python -m heatwave.events.catalogue --events "$case_dir/events.nc" --labels-out "$case_dir/catalogue.nc" --summary-out "$case_dir/catalogue.csv"
python -m heatwave.report
```

</details>

## File formats and methods

Each grid cell needs three consecutive days above its local 90th percentile. Daily footprints join hot cells along shared edges. A seasonal event links footprints that overlap on consecutive days.

<details>
<summary>NetCDF fields, CSV columns and calculation rules (v1)</summary>

### Common grid

NetCDF fields use `(time, lat, lon)` and carry `contract_version = "1"`. The `time` axis has unique, increasing Gregorian timestamps at midnight UTC. The spatial axes are regular, increasing WGS 84 cell centres, with at least two centres per axis. The coordinate units are `degrees_north` and `degrees_east`. All stages preserve the input grid. `events.nc`, `footprints.nc` and `catalogue.nc` also carry a scalar `crs` variable, the CF grid mapping for EPSG:4326, so that GIS software can place and reproject the fields. Temperature fields use NaN for missing values. The Milan grid has 9 × 15 cells at 0.1° spacing, centred on 45.1–45.9°N and 8.6–10.0°E.

### A · Ingest

- `baseline.nc` contains May–September of each year from 1991 through 2020. `target.nc` contains May–September 2022. Dates between reference seasons are outside the requested period.
- `tx_c` stores the daily maximum 2 m air temperature as float32 in `degC`. For ARCO, take the maximum of the 24 hourly values in each UTC day, then subtract 273.15 from Kelvin. Cached CDS daily files already contain the maximum.
- Match the dates and grid to the request. Each cube records `source`, `source_doi`, `requested_bounds` (north, west, south, east), `requested_period` and `day_timezone = "UTC"`. The ARCO DOI is `10.24381/ee82e357`. The CDS daily DOI is `10.24381/cds.e9c9c792`.

### B · Events

For each cell and each of the 92 days from 1 June to 31 August, calculate the linear P90 from the same calendar date plus seven days on each side in each reference year. Use finite values. A threshold needs at least 90% of the expected samples, rounded up. For Milan, that is 405 out of 450.

Mark every day in a run of at least three consecutive days strictly above P90 within June–August. A day at or below P90 or with a missing input breaks the run. Fill a missing target date with NaN temperature and excess, keep its P90 where available, and set its flag to `-1`.

| Field in `events.nc` | Meaning |
| --- | --- |
| `tx_c` | Daily maximum temperature in °C |
| `p90_c` | Reference threshold in °C |
| `excess_c` | Signed temperature difference `tx_c − p90_c` in °C |
| `heatwave_flag` | Signed byte. `1` qualifying day, `0` observed without a qualifying run, `-1` unknown |

Write temperature fields as floats and store literal flag codes. The output records `percentile = 90`, `window_days = 15`, `min_run_days = 3`, `minimum_reference_coverage = 0.9` and `baseline_years`.

### C · Footprints

Group flag-`1` cells that share an edge. Start at ID 1 each day and assign IDs by the first cell in row order, scanning longitude across each row and increasing latitude between rows.

- `footprints.nc` keeps every date and stores signed integer `footprint_id` values. Positive IDs identify components, `0` marks background and `-1` marks unknown cells. Store the codes directly and record `connectivity = 4` and `earth_radius_km = 6371.0088`.
- `footprints.csv` is UTF-8. Its columns are `date,footprint_id,cell_count,area_km2,peak_excess_c`, with one row per positive ID, sorted by date and then ID. Each row counts its labelled cells, sums their areas and records their largest finite excess. A run with zero components produces the CSV header.

Place cell edges at adjacent centre midpoints and extend the outside edges by half a grid step. In radians, the area is `R² × |sin(φnorth) − sin(φsouth)| × |λeast − λwest|`, with `R = 6371.0088 km`. Use the full area of each grid cell and round for display only. Area tests use relative tolerance 0.00001 and absolute tolerance 0.000001 km². Dates, flags, IDs and counts match exactly.

### D · Event catalogue

Each cell with `heatwave_flag == 1` on one UTC day is a hot cell-day. Link it to hot cells sharing an edge on that day and to the same cell on the previous or next day. Diagonals, gaps and shifts without overlap do not create links. Each connected group gets one ID for the whole summer. For example, two regions that later merge share an ID from the beginning, even if they subsequently split.

`catalogue.nc` stores signed int32 `event_id(time, lat, lon)` values. Unknown cells keep the literal value `-1`, background cells keep `0` and events start at `1`. Number events by start date. Break ties by the first hot cell on that date in increasing latitude, then longitude. The global attributes include `connectivity = 6` and `earth_radius_km = 6371.0088`.

`catalogue.csv` is UTF-8 with one row per event in ID order. A season without events produces only the header. Dates use `YYYY-MM-DD` in UTC. For equal maxima, record the earliest date.

| Column | Meaning |
| --- | --- |
| `event_id` | Positive ID from the seasonal raster |
| `start` | First day of the event |
| `end` | Last day of the event |
| `duration_days` | Number of days from start through end, inclusive |
| `cell_count` | Number of distinct grid cells reached at least once |
| `cell_days` | Number of hot cell-days, counting a cell once for each day it participates |
| `max_area_km2` | Largest single-day sum of the event's cell areas, using the formula in section C |
| `max_area_date` | Day of maximum area |
| `peak_excess_c` | Largest `excess_c` across all hot cell-days in this event, in °C |
| `peak_date` | Day of peak excess |
| `mean_excess_c` | Arithmetic mean of `excess_c` in °C, with equal weight per hot cell-day |
| `touches_grid_edge` | `True` if the event reaches an outer row or column, otherwise `False` |
| `touches_season_edge` | `True` if the event includes 1 June or 31 August, otherwise `False` |

An event that reaches the grid edge may continue outside the study area, so its observed maximum area is a lower bound. An event that reaches the season edge may start earlier or end later, so its observed duration is a lower bound. In the Milan example, the 48 daily footprints form seven events. All seven touch the grid edge and none touches a season edge.

</details>

## Python API

Use [detect_events](src/heatwave/events/detect.py) for temperature grids, [label_summer](src/heatwave/footprints/summarize.py) for daily regions and [label_events](src/heatwave/events/catalogue.py) for seasonal IDs. The [interactive report](src/heatwave/interactive.py) adds zoom and a date slider.

## Contributing

Start a branch from `main` and add a test for your change. In the pull request, describe the change, who uses the output, the command you ran and its result.

```bash
python -m pip install -e '.[test,interactive]'
python -m pytest -q
HEATWAVE_RUN_DIR=data/examples/milan python -m pytest -q tests/real/test_case.py
```

The first pytest command runs the unit tests. The second recomputes results from the bundled Milan inputs and checks them against the saved outputs. [Project checks](.github/workflows/tests.yml) runs both on pull requests and pushes to `main`. A fresh ARCO run is available through the manual `verify_real` option on `main` with the `CDSAPI_KEY` repository secret.

<details>
<summary>Team roles and release checklist</summary>

| Owner | Module | Branch |
| --- | --- | --- |
| FJ | Ingest, shared files and dependencies | `ingest/<task>` |
| YH | Events | `events/<task>` |
| FY | Footprints | `footprints/<task>` |

Each member maintains their module, tests and documentation and pushes their own commits. Agree on file changes with the next stage’s owner and update the format rules above. Explain scientific choices in docstrings and comments.

Use initials and a private GitHub noreply address for public commits. Keep credentials, personal paths, raw downloads and working results local. Cite the source of any public example. Review outgoing commits, notebook metadata and binary files before publishing. Report exposures privately and rotate exposed credentials.

FJ tests each batch on local `dev`, merges into local `main`, pushes `origin main`, verifies the remote commit and returns to `dev`.

</details>

<details>
<summary>Repository tree and file descriptions</summary>

```text
.
├── .gitignore                         # Excludes local data, outputs and build files.
├── environment.yml                    # Conda dependencies.
├── LICENSE                            # GNU GPL v3 licence.
├── pyproject.toml                     # Package metadata, dependencies and pytest settings.
├── uv.lock                            # Dependency versions for uv.
├── README.md                          # Project overview, quick start and file guide.
├── .github/
│   ├── scripts/
│   │   └── check_publication.py       # Checks outgoing commit identities and tracked paths.
│   └── workflows/
│       └── tests.yml                  # Runs automated tests on GitHub.
├── data/
│   └── examples/
│       ├── milan/                     # Finished Milan case, inputs and results.
│       ├── pilot_milan_cell.csv       # Seven ERA5-Land daily maxima at one Milan grid cell.
│       └── synthetic/
│           ├── baseline_fixture.nc    # Synthetic reference temperatures.
│           ├── events_fixture.nc      # Expected synthetic heatwave layers and flags.
│           ├── target_fixture.nc      # Synthetic temperatures with hot spells and missing data.
│           └── worked_example.csv     # Expected heatwave flags and footprint IDs.
├── notebooks/
│   ├── 00_fixture.ipynb               # Walks through the synthetic example.
│   ├── 00_pilot.ipynb                 # Maps the seven-day CDS pilot.
│   └── 01_case.ipynb                  # Explores the Milan case figures interactively.
├── src/
│   └── heatwave/
│       ├── __init__.py                # Initializes the heatwave package.
│       ├── _labels.py                 # Shared command and file handling for labelled regions.
│       ├── _handoff.py                # Checks shared NetCDF fields and stages output files.
│       ├── _style.py                 # Shared map scale, aspect ratio and colours.
│       ├── milan.json                 # Offline province boundaries, rivers and cities.
│       ├── playback.js                # Day-by-day controls for the exported map.
│       ├── interactive.py             # Plotly figures for Jupyter and local HTML reports.
│       ├── report.py                  # Plots temperatures, affected area and footprints.
│       ├── events/
│       │   ├── __init__.py            # Initializes the events package.
│       │   ├── catalogue.py           # Links overlapping hot regions across days.
│       │   └── detect.py              # Calculates thresholds and flags heatwave days.
│       ├── footprints/
│       │   ├── __init__.py            # Initializes the footprints package.
│       │   └── summarize.py           # Labels connected hot cells and summarizes their area.
│       └── ingest/
│           ├── __init__.py            # Initializes the ingest package.
│           ├── arco.py                # Converts hourly ARCO temperatures to daily maxima.
│           ├── cache.py               # Finds cached CDS files and opens NetCDFs in ZIPs.
│           ├── check.py               # Validates Milan inputs and compares them with the CDS pilot.
│           ├── download.py            # Downloads CDS data or imports a browser download.
│           ├── normalize.py           # Converts cached CDS data into standard input files.
│           ├── provider.py            # Converts CDS fields into a standard Celsius dataset.
│           └── requests.py            # Defines Milan bounds, dates and CDS request parameters.
└── tests/
    ├── build_fixtures.py              # Rebuilds the synthetic examples.
    ├── real/
    │   ├── conftest.py                # Locates Milan data for integration tests.
    │   ├── test_case.py               # Recomputes and validates the full Milan case.
    │   ├── test_pilot.py              # Compares the CDS pilot with the sample CSV.
    │   └── test_raw_handoff.py        # Compares normalized temperatures with raw CDS files.
    └── unit/
        ├── conftest.py                # Shared hand-calculated report case.
        ├── test_arco.py               # Tests hourly-to-daily aggregation.
        ├── test_catalogue.py          # Tests event duration, extent and boundary flags.
        ├── test_download.py           # Tests requests, cache reuse and downloads.
        ├── test_events.py             # Tests heatwave detection on synthetic data.
        ├── test_footprints.py         # Tests footprint labels and area totals.
        ├── test_interactive.py        # Tests interactive figure values and HTML export.
        ├── test_ingest_check.py       # Tests whether the input checker catches missing dates.
        ├── test_normalize.py          # Tests conversion of cached CDS files.
        └── test_report.py             # Tests plot inputs and image exports.
```

</details>

## Sources

The [Milan map](src/heatwave/milan.json) uses [Istat 2022 province and metropolitan boundaries](https://www.istat.it/storage/cartografia/confini_amministrativi/generalizzati/Limiti01012022_g.zip) ([CC BY 4.0](https://www.istat.it/note-legali/)), [Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/) 1:10m rivers including the Europe supplement (public domain) and nine [GeoNames](https://www.geonames.org/export/) city points (CC BY). Lines were clipped to the grid edges and simplified at 0.003° in WGS 84. These layers provide geographic context only.

The Milan inputs contain modified Copernicus Climate Change Service information. We converted hourly ERA5-Land temperatures to daily maxima in Celsius. [ERA5-Land ARCO](https://doi.org/10.24381/ee82e357) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · [CDS daily pilot](https://doi.org/10.24381/cds.e9c9c792)

The calendar-day threshold and minimum run length follow [Perkins and Alexander](https://doi.org/10.1175/JCLI-D-12-00383.1). For the Milan case see [Falasca et al.](https://doi.org/10.1016/j.uclim.2023.101728).
