# API reference

Each stage is a module with a command-line entry point and plain Python functions. The pages below are generated from the docstrings in `src/heatwave/`.

| Stage | Module | Command | Writes |
| --- | --- | --- | --- |
| [Ingest](ingest.md) | `heatwave.ingest` | `python -m heatwave.ingest.arco` | `baseline.nc`, `target.nc` |
| [Events](events.md) | `heatwave.events.detect` | `python -m heatwave.events.detect` | `events.nc` |
| [Footprints](footprints.md) | `heatwave.footprints.summarize` | `python -m heatwave.footprints.summarize` | `footprints.nc`, `footprints.csv` |
| [Event catalogue](events.md#event-catalogue) | `heatwave.events.catalogue` | `python -m heatwave.events.catalogue` | `catalogue.nc`, `catalogue.csv` |
| [Report](report.md) | `heatwave.report`, `heatwave.interactive` | `python -m heatwave.report` | `reports/milan/*.png`, interactive HTML |
| [Shared handoff](handoff.md) | `heatwave._handoff` | | Grid checks and safe publishing |

The exact file formats are in the [file guide](../v1.md).
