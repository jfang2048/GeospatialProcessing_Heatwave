"""MkDocs hooks for the Heatwave documentation site.

The guides in docs/ link to files outside the docs folder, such as the README,
notebooks and tests. Those links work on GitHub but not in the built site, so
on_page_markdown points them at the matching site page or at the file on GitHub.
on_post_build turns the synthetic worked example CSV into JSON for the
interactive page, so the site always shows the committed expected answers.
"""

import csv
import json
import re
from pathlib import Path

REPOSITORY = "https://github.com/jfang2048/GeospatialProcessing_Heatwave/blob/main/"
README_TARGETS = {"#quick-start": "getting-started.md"}
LINK = re.compile(r"\]\(\.\./([^)\s#]+)(#[^)\s]*)?\)")


def _rewrite(match):
    path, anchor = match.group(1), match.group(2) or ""
    if path == "README.md":
        return f"]({README_TARGETS.get(anchor, 'index.md')})"
    return f"]({REPOSITORY}{path}{anchor})"


def on_page_markdown(markdown, page, **kwargs):
    if page.file.src_uri.count("/"):
        return markdown
    return LINK.sub(_rewrite, markdown)


def on_post_build(config, **kwargs):
    """Publish the synthetic worked example as JSON for the interactive page."""
    root = Path(config.config_file_path).parent
    source = root / "data/examples/synthetic/worked_example.csv"
    cells = []
    with source.open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            cells.append({
                "date": row["date"],
                "lat": float(row["lat"]),
                "lon": float(row["lon"]),
                "tx": float(row["tx_c"]) if row["tx_c"] else None,
                "p90": float(row["p90_c"]),
                "flag": int(row["heatwave_flag"]),
                "id": int(row["footprint_id"]),
            })
    target = Path(config.site_dir) / "assets/worked_example.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {"source": source.relative_to(root).as_posix(), "cells": cells}
    target.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")


RAW_PAGE_LINK = re.compile(r'href="((?:[\w-]+/)*[\w-]+)\.md"')


def on_page_content(html, page, config, **kwargs):
    """Resolve .md links written inside raw HTML on the home page, such as the stage cards."""
    if page.file.src_uri != "index.md":
        return html
    suffix = "/" if config.use_directory_urls else ".html"
    return RAW_PAGE_LINK.sub(lambda m: f'href="{m.group(1)}{suffix}"', html)
