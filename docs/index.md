---
template: home.html
title: Heatwave
hide:
  - navigation
  - toc
---

<div class="hw-head" markdown>

<p class="hw-kicker">§ 1 · Pipeline</p>

## Four stages, each with an explicit handoff

Every stage reads named NetCDF files, checks them against the [v1 file guide](v1.md), and only publishes complete outputs.

</div>

<div class="hw-steps" markdown>

<a class="hw-step" href="api/ingest.md">
  <span class="hw-step__n">01</span>
  <strong>Ingest</strong>
  <span class="hw-step__desc">Hourly ERA5-Land to daily maximum in °C on a common grid.</span>
  <span class="hw-step__files"><code>baseline.nc</code> <code>target.nc</code></span>
</a>

<a class="hw-step" href="api/events.md">
  <span class="hw-step__n">02</span>
  <strong>Events</strong>
  <span class="hw-step__desc">Calendar-day P90 per cell, then runs of three or more hot days.</span>
  <span class="hw-step__files"><code>events.nc</code></span>
</a>

<a class="hw-step" href="api/footprints.md">
  <span class="hw-step__n">03</span>
  <strong>Footprints</strong>
  <span class="hw-step__desc">Edge-connected hot cells, labelled daily and measured in km².</span>
  <span class="hw-step__files"><code>footprints.nc</code> <code>footprints.csv</code></span>
</a>

<a class="hw-step" href="api/report.md">
  <span class="hw-step__n">04</span>
  <strong>Report</strong>
  <span class="hw-step__desc">Cell time series, daily affected area and the peak-day map.</span>
  <span class="hw-step__files"><code>reports/milan/*.png</code></span>
</a>

</div>

<div class="hw-head" markdown>

<p class="hw-kicker">§ 2 · Method</p>

## Careful defaults for a reproducible case study

</div>

<div class="hw-features" markdown>

<div markdown>
:material-calendar-range: **Local, seasonal thresholds**

Each cell gets its own P90 from the same calendar date ± 7 days across 30 reference summers, with a 90 % coverage rule.
</div>

<div markdown>
:material-chart-timeline-variant: **Strict run detection**

Only runs of three or more days strictly above P90 count. Missing data breaks a run and stays unknown, never cool.
</div>

<div markdown>
:material-vector-square: **Area on the sphere**

Cell areas use exact spherical edges with R = 6371.0088 km, so a footprint's km² changes with latitude.
</div>

<div markdown>
:material-shield-check-outline: **Checked handoffs**

Every stage validates grid, dates, units and literal codes, then writes to a staging file before publishing.
</div>

<div markdown>
:material-flask-outline: **Offline fixtures**

A 2 × 3 synthetic grid with known answers covers every stage, so the tests run without downloads.
</div>

<div markdown>
:material-language-python: **Functions and commands**

Each stage is a plain Python function and a `python -m` command, so it works in scripts and in Jupyter.
</div>

</div>

<div class="hw-head" markdown>

<p class="hw-kicker">§ 3 · Usage</p>

## Run the Milan case

</div>

=== "Command line"

    ```bash
    python -m heatwave.ingest.arco
    python -m heatwave.events.detect \
      --baseline data/processed/milan/baseline.nc \
      --target data/processed/milan/target.nc \
      --out data/processed/milan/events.nc
    python -m heatwave.footprints.summarize \
      --events data/processed/milan/events.nc \
      --labels-out data/processed/milan/footprints.nc \
      --summary-out data/processed/milan/footprints.csv
    python -m heatwave.report
    ```

=== "Python"

    ```python
    from heatwave.events.detect import run as detect
    from heatwave.footprints.summarize import summarize
    from heatwave.report import figures

    case = "data/processed/milan"
    detect(f"{case}/baseline.nc", f"{case}/target.nc", f"{case}/events.nc")
    summarize(f"{case}/events.nc", f"{case}/footprints.nc", f"{case}/footprints.csv")
    figs = figures(case)
    ```

<div class="hw-next" markdown>

[Get started :material-arrow-right:](getting-started.md){ .hw-next__card }
[Worked example :material-arrow-right:](worked-example.md){ .hw-next__card }
[File guide (v1) :material-arrow-right:](v1.md){ .hw-next__card }

</div>
