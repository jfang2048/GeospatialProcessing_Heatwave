# Events

Calculates the calendar-day P90 for each cell and flags runs of at least three hot days. Owner: YH. [Specification](../v1.md#b-events)

```bash
python -m heatwave.events.detect --baseline baseline.nc --target target.nc --out events.nc
```

::: heatwave.events.detect
