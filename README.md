# Daily heatwave footprints around Milan

`heatwave` is a small Python library for tracking how much of the Milan area was affected by heatwaves in summer 2022. It compares ERA5-Land daily maximum temperatures with a local 1991–2020 reference. When a grid cell stays above its threshold for at least three days, the library marks those days and groups neighbouring hot cells into daily footprints. The result is a map of each footprint and a table of its area and peak temperature excess.

## Quick start

Run these commands from the repository root to install the library and open the worked example.

```bash
conda env create -f environment.yml
conda activate gprocessing-heatwave
python -m pip install -e .
jupyter lab notebooks/00_fixture.ipynb
```

The notebook uses the included synthetic data. For zoomable, hoverable figures in Jupyter, install `python -m pip install -e '.[interactive]'` and open the [case notebook](notebooks/01_case.ipynb). For the real case, see [CDS setup](docs/cds-setup.md), [data access and sharing](docs/data.md) and [case commands](docs/workflow.md). Run `python -m pytest -q` for the offline tests. To browse the documentation site locally, run `python -m pip install -r docs/requirements.txt` and `mkdocs serve`.

## Call flow

```mermaid
flowchart TD
    A["Ingest · heatwave.ingest.arco"] -->|"baseline.nc + target.nc"| B["Detect heatwaves · heatwave.events.detect"]
    B -->|"events.nc"| C["Summarize footprints · heatwave.footprints.summarize"]
    C -->|"footprints.nc + footprints.csv"| D["Plot results · heatwave.report"]
```

The report also reads `target.nc` and `events.nc`. Case data goes in `data/processed/milan/` and figures go in `reports/milan/`.

## Repository tree

```text
.
├── .gitignore                         # Excludes local data, outputs and build files.
├── AGENTS.md                          # Team ownership and contribution rules.
├── environment.yml                    # Conda dependencies.
├── LICENSE                            # GNU GPL v3 licence.
├── mkdocs.yml                         # Documentation site settings and navigation.
├── pyproject.toml                     # Package metadata, dependencies and pytest settings.
├── README.md                          # Project overview, quick start and file guide.
├── .github/
│   ├── pull_request_template.md       # Pull request checklist.
│   ├── scripts/
│   │   └── check_publication.py       # Checks outgoing commit identities and tracked paths.
│   └── workflows/
│       ├── docs.yml                   # Builds the documentation site and publishes it to GitHub Pages.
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
├── docs/
│   ├── api/                           # API reference pages generated from the docstrings.
│   ├── assets/logo.svg                # Site logo and favicon.
│   ├── cds-setup.md                   # CDS token and environment setup.
│   ├── data.md                        # How to get and share Milan inputs.
│   ├── geography.md                   # Study area and how to read the figures.
│   ├── getting-started.md             # Site page: installation and first run.
│   ├── how-it-works.md                # Site page: the method behind each stage.
│   ├── index.md                       # Site home page.
│   ├── javascripts/worked-example.js  # Interactive map for the worked example page.
│   ├── requirements.txt               # Packages for building the documentation site.
│   ├── stylesheets/heatwave.css       # Site colours, home page and dark mode.
│   ├── v1.md                          # File formats, fields and units between stages.
│   ├── worked-example.md              # Site page: the synthetic example, day by day.
│   └── workflow.md                    # Milan commands, tests and troubleshooting.
├── docs_theme/
│   ├── hooks.py                       # Rewrites repository links and exports the worked example.
│   └── overrides/                     # Home page template and animated hero grid.
├── notebooks/
│   ├── 00_fixture.ipynb               # Walks through the synthetic example.
│   ├── 00_pilot.ipynb                 # Maps the seven-day CDS pilot.
│   └── 01_case.ipynb                  # Explores the Milan case figures interactively.
├── src/
│   └── heatwave/
│       ├── __init__.py                # Initializes the heatwave package.
│       ├── _handoff.py                # Checks shared NetCDF fields and stages output files.
│       ├── interactive.py             # Plotly figures for Jupyter and HTML pages.
│       ├── report.py                  # Plots temperatures, affected area and footprints.
│       ├── events/
│       │   ├── __init__.py            # Initializes the events package.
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
        ├── test_download.py           # Tests requests, cache reuse and downloads.
        ├── test_events.py             # Tests heatwave detection on synthetic data.
        ├── test_footprints.py         # Tests footprint labels and area totals.
        ├── test_interactive.py        # Tests interactive figure values and HTML export.
        ├── test_ingest_check.py       # Tests whether the input checker catches missing dates.
        ├── test_normalize.py          # Tests conversion of cached CDS files.
        └── test_report.py             # Tests plot inputs and image exports.
```
