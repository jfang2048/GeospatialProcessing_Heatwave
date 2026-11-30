# Footprints

Labels edge-connected heatwave cells on each day and measures their area. Owner: FY. [Specification](../v1.md#c-footprints)

```bash
python -m heatwave.footprints.summarize --events events.nc \
  --labels-out footprints.nc --summary-out footprints.csv
```

::: heatwave.footprints.summarize
