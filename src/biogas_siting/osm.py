"""Gas pipelines in Poland from OpenStreetMap (Overpass API, ODbL).

OpenStreetMap maps the transmission network well but only a small part of the distribution network, so a
large distance to a mapped pipeline does not mean there is no gas grid nearby.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import requests

OVERPASS = "https://overpass-api.de/api/interpreter"
QUERY = """[out:json][timeout:180];
area["ISO3166-1"="PL"][admin_level=2]->.pl;
(way["man_made"="pipeline"]["substance"~"^(gas|natural_gas|cng|lng|biogas|methane)$"](area.pl);
 way["man_made"="pipeline"]["type"="gas"](area.pl););
out tags geom qt;"""


def fetch(path: Path) -> Path:
    r = requests.post(OVERPASS, data={"data": QUERY}, timeout=300,
                      headers={"User-Agent": "pl-biogas-siting (open-data research)"})
    r.raise_for_status()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(r.content)
    return path


def read(path: Path) -> tuple[list[dict], str]:
    """Pipelines as [{'id', 'operator', 'pressure', 'lon': [...], 'lat': [...]}] plus the OSM timestamp."""
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    lines = []
    for e in d["elements"]:
        g = e.get("geometry") or []
        if len(g) < 2:
            continue
        t = e.get("tags", {})
        lines.append({"id": e["id"], "operator": t.get("operator", ""), "pressure": t.get("pressure", ""),
                      "lon": [p["lon"] for p in g], "lat": [p["lat"] for p in g]})
    return lines, d.get("osm3s", {}).get("timestamp_osm_base", "")


def densify(lines_xy: list[tuple[np.ndarray, np.ndarray]], step: float = 250.0) -> np.ndarray:
    """Points every ``step`` metres along each polyline (EPSG:2180), for nearest-distance queries."""
    pts = []
    for x, y in lines_xy:
        for x0, y0, x1, y1 in zip(x[:-1], y[:-1], x[1:], y[1:], strict=True):
            n = max(1, int(np.ceil(np.hypot(x1 - x0, y1 - y0) / step)))
            t = np.linspace(0.0, 1.0, n, endpoint=False)
            pts.append(np.column_stack([x0 + t * (x1 - x0), y0 + t * (y1 - y0)]))
        pts.append(np.array([[x[-1], y[-1]]]))
    return np.vstack(pts) if pts else np.empty((0, 2))


def length_km(lines_xy: list[tuple[np.ndarray, np.ndarray]]) -> float:
    return float(sum(np.hypot(np.diff(x), np.diff(y)).sum() for x, y in lines_xy) / 1000.0)


def project(lines: list[dict]) -> list[tuple[np.ndarray, np.ndarray]]:
    from biogas_siting.prng import to_xy

    return [to_xy(np.array(ln["lon"]), np.array(ln["lat"])) for ln in lines]


def to_frame(lines: list[dict]) -> pd.DataFrame:
    return pd.DataFrame([{k: v for k, v in ln.items() if k not in ("lon", "lat")} for ln in lines])
