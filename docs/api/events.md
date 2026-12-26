# Events

Calculates the calendar-day P90 for each cell and flags runs of at least three hot days. Owner: YH. [Specification](../v1.md#b-events)

```bash
python -m heatwave.events.detect --baseline baseline.nc --target target.nc --out events.nc
```

::: heatwave.events.detect

## Event catalogue

Links hot cells across space and time to assign one ID per summer event. [File format and boundary flags](../v1.md#d-event-catalogue)

```bash
python -m heatwave.events.catalogue --events events.nc \
  --labels-out catalogue.nc --summary-out catalogue.csv
```

::: heatwave.events.catalogue
