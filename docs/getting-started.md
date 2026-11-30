# Get started

`heatwave` needs Python 3.12 or later. The project environment installs everything for the stages, the report and the notebooks.

## Install

=== "conda"

    ```bash
    conda env create -f environment.yml
    conda activate gprocessing-heatwave
    python -m pip install -e .
    ```

=== "pip"

    ```bash
    python -m pip install -e '.[report,test]'
    # add ARCO support for the full Milan download
    python -m pip install -e '.[arco]'
    ```

=== "uv"

    ```bash
    uv run --isolated --no-project --python 3.12 --with '.[arco]' python -m heatwave.ingest.arco
    ```

| Extra | Adds | Needed for |
| --- | --- | --- |
| `arco` | Zarr 3, fsspec, aiohttp | Reading hourly ERA5-Land from ARCO |
| `download` | cdsapi | The seven-day CDS pilot |
| `report` | Matplotlib | The three report figures |
| `test` | pytest | The offline test suite |

## Try it offline

The repository includes a small synthetic case with known answers. Open the fixture notebook or run the tests.

```bash
jupyter lab notebooks/00_fixture.ipynb
python -m pytest -q
```

!!! tip "See it in the browser"
    The [worked example](worked-example.md) shows the same synthetic grid as an interactive map, day by day.

## Run the real case

1. Set up your [CDS token](cds-setup.md).
2. Read the inputs with `python -m heatwave.ingest.arco`, or get the two files from a teammate ([data guide](data.md)).
3. Follow the [Milan case commands](workflow.md) for Events, Footprints and the report.

## Use it from Python

Every command is a thin wrapper around a function, so you can run the stages inside a notebook.

```python
from heatwave.events.detect import run as detect
from heatwave.footprints.summarize import summarize
from heatwave.report import figures

case = "data/processed/milan"
detect(f"{case}/baseline.nc", f"{case}/target.nc", f"{case}/events.nc")
summarize(f"{case}/events.nc", f"{case}/footprints.nc", f"{case}/footprints.csv")
figs = figures(case)  # named Matplotlib figures
```

Output paths must be new files. Give each run its own folder to keep earlier results.

## Build these docs

```bash
python -m pip install -r docs/requirements.txt
mkdocs serve        # live preview at http://127.0.0.1:8000
mkdocs build --strict
```
