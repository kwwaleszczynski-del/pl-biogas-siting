"""Gmina boundaries from the State Register of Boundaries (PRG, GUGiK).

The national GML package (258 MB) is read once; only the gmina layer is used. The boundaries are simplified
as a coverage (shared edges stay shared, so neighbouring gminas keep touching) and written to the dashboard
with delta-encoded coordinates. The full-resolution data stay in data/.
"""

from __future__ import annotations

import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pandas as pd

GML = "{http://www.opengis.net/gml/3.2}"
PRG = "{urn:gugik:specyfikacje:gmlas:PanstowyRejestrGranic:1.0}"
LAYER = "A03_Granice_gmin.gml"


def _ring(pos_list: str) -> np.ndarray:
    v = np.array(pos_list.split(), dtype=float)
    return v.reshape(-1, 2)


def _polygons(geom: ET.Element) -> list[tuple[np.ndarray, list[np.ndarray]]]:
    """(exterior, [interiors]) of every polygon patch or polygon in a geometry element."""
    out = []
    for patch in list(geom.iter(f"{GML}PolygonPatch")) + list(geom.iter(f"{GML}Polygon")):
        ext = patch.find(f"{GML}exterior/{GML}LinearRing/{GML}posList")
        ints = [_ring(e.text) for e in patch.findall(f"{GML}interior/{GML}LinearRing/{GML}posList")]
        out.append((_ring(ext.text), ints))
    return out


def read_gminas(source) -> pd.DataFrame:
    """Gminas from the PRG gmina layer: teryt, name, area_km2 and a shapely geometry in EPSG:2180.

    ``source`` is the national zip or the extracted A03 GML file (or any file-like object with that content)."""
    from shapely.geometry import MultiPolygon, Polygon

    if isinstance(source, (str, Path)) and str(source).endswith(".zip"):
        with zipfile.ZipFile(source) as z, z.open(LAYER) as f:
            return read_gminas(f)
    rows = []
    for _, el in ET.iterparse(source, events=("end",)):
        if el.tag != f"{PRG}A03_Granice_gmin":
            continue
        geom = el.find(f"{PRG}geometria")
        polys = [Polygon(ext, ints) for ext, ints in _polygons(geom)]
        rows.append({"teryt": el.findtext(f"{PRG}JPT_KOD_JE"), "name": el.findtext(f"{PRG}JPT_NAZWA_"),
                     "area_km2": float(el.findtext(f"{PRG}JPT_POWIER") or "nan") / 100.0,
                     "geometry": polys[0] if len(polys) == 1 else MultiPolygon(polys)})
        el.clear()
    return pd.DataFrame(rows)


def simplify(geoms: list, tolerance: float) -> list:
    """Simplify a set of polygons that tile the country without opening gaps between neighbours."""
    import shapely

    return list(shapely.coverage_simplify(np.asarray(geoms, dtype=object), tolerance))


def encode(geom, digits: int = 4) -> list[list[list[int]]]:
    """A polygon or multipolygon (EPSG:2180) as [polygon][ring] lists of lat/lon integers x 10^digits,
    delta-encoded [lat0, lon0, dlat1, dlon1, ...]; the first ring of a polygon is its exterior."""
    from biogas_siting.prng import to_lonlat

    out = []
    for p in getattr(geom, "geoms", [geom]):
        rings = []
        for ring in [p.exterior, *p.interiors]:
            xy = np.asarray(ring.coords)
            lon, lat = to_lonlat(xy[:, 0], xy[:, 1])
            q = np.round(np.column_stack([lat, lon]) * 10**digits).astype(np.int64)
            q = q[np.r_[True, np.any(np.diff(q, axis=0) != 0, axis=1)]]  # drop repeats after rounding
            rings.append(np.vstack([q[:1], np.diff(q, axis=0)]).ravel().tolist())
        out.append(rings)
    return out


def decode(polys: list[list[list[int]]], digits: int = 4) -> list[list[np.ndarray]]:
    """Inverse of :func:`encode` (used in tests; the dashboard does the same in JavaScript)."""
    return [[np.cumsum(np.asarray(r, dtype=np.int64).reshape(-1, 2), axis=0) / 10**digits for r in p] for p in polys]
