# How it works

The library answers one question for every summer day and every grid cell: *was this cell part of a heatwave, and how large was the hot area it belonged to?* The [file guide](v1.md) is the exact specification. This page explains the idea behind each step.

```mermaid
flowchart LR
    A[("Hourly ERA5-Land<br/>2 m temperature")] -->|"max of 24 UTC hours"| B["baseline.nc<br/>1991–2020"]
    A -->|"max of 24 UTC hours"| C["target.nc<br/>2022"]
    B -->|"P90 per cell and date"| D["events.nc"]
    C --> D
    D -->|"4-connected labels"| E["footprints.nc"]
    D --> F["footprints.csv"]
    E --> G["Report figures"]
    F --> G
```

## 1 · Daily maxima on a common grid

Ingest reads hourly 2 m air temperature, keeps complete UTC days, and stores the daily maximum as `tx_c` in °C. Both files share the same regular latitude and longitude centres. Missing cells stay `NaN`.

## 2 · A local threshold for each calendar day

For each cell and each day from 1 June to 31 August, Events pools the 15 days centred on that calendar date in each of the 30 reference years and takes the linear 90th percentile. The threshold needs at least 90 % of the expected samples, which is 405 of 450 for Milan.

!!! example "Reading the threshold"
    A P90 of 33.1 °C on 20 July means that, in the reference summers, only one day in ten around 20 July was hotter than 33.1 °C at that cell.

## 3 · Runs of at least three hot days

A day counts when the temperature is **strictly above** its P90 and it belongs to a run of at least three such days. A day at or below the threshold, or a missing day, ends the run.

| `heatwave_flag` | Meaning |
| :-: | --- |
| `1` | Part of a qualifying run |
| `0` | Observed, but not part of a qualifying run |
| `-1` | Unknown, because the input or threshold is missing |

## 4 · Daily footprints

On each day, Footprints joins flag-`1` cells that share an edge (4-connectivity). IDs restart at 1 every day and follow the first cell in row order, so the same ID on two days is not the same object.

Each cell's area uses its full spherical extent, with edges halfway between centres:

```text
area = R² × |sin(φ_north) − sin(φ_south)| × |λ_east − λ_west|     R = 6371.0088 km
```

A Milan cell near 45.5° N covers about 86.66 km². The CSV row for a footprint sums its cell areas and records the largest finite temperature excess.

## 5 · Figures

The report checks that the raster and CSV agree, then draws a cell time series, the daily affected area with data coverage, and a map of the peak day. [How to read the figures](geography.md)
