# Worked example

This is the synthetic 2 × 3 grid from `data/examples/synthetic/`, with the expected answers from `worked_example.csv`. Move through the five days and switch layers to see how temperatures become flags and flags become footprints.

<div class="hw-explorer" data-src="assets/worked_example.json">
  <noscript>This interactive example needs JavaScript. The data is in <code>data/examples/synthetic/worked_example.csv</code>.</noscript>
</div>

## What to notice

- **1 June.** Two separate footprints appear. The hot cell at 45.5° N, 9.3° E touches the others only diagonally, so it gets its own ID.
- **45.5° N, 9.1° E is hot but never flagged.** It is above P90 on 1 and 2 June, but on 3 June it is exactly 30.0 °C. A value equal to the threshold does not count, so the run lasts only two days.
- **2 June.** The cell at 45.5° N, 9.2° E is missing. Its flag and ID are `-1`, and the gap breaks its run even though it is hot on both sides.
- **3 June.** The two footprints continue for a third day.
- **4 and 5 June.** Every cell is at or below its threshold, so these days have no footprints and no CSV rows.

!!! note "Footprint IDs restart every day"
    ID 1 on 1 June and ID 1 on 2 June are numbered independently. Track a footprint over time by its cells, not by its ID.

Regenerate the fixture files with `python tests/build_fixtures.py`, and step through the same case in [`notebooks/00_fixture.ipynb`](https://github.com/jfang2048/GeospatialProcessing_Heatwave/blob/main/notebooks/00_fixture.ipynb).
