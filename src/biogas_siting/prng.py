"""Localities from the State Register of Geographical Names (PRNG, GUGiK).

PRNG gives every named locality in Poland with PUWG 1992 coordinates (EPSG:2180) and the TERYT code of its
gmina. It is used for three things: as the settlement mass points that spread each gmina's census totals over
its farmland (dasymetric allocation), to geocode the biogas register and the DSO station names, and as the
land mask of the hexagon grid.
"""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd

# settlement types that carry farms; forest lodges, tourist huts and town quarters are left out
RURAL_KINDS = {
    "wieś", "część wsi", "przysiółek wsi", "osada", "kolonia wsi", "kolonia", "osada wsi", "część kolonii",
    "przysiółek", "część osady", "przysiółek kolonii", "przysiółek osady", "kolonia kolonii", "kolonia osady",
    "osada osady", "osiedle wsi", "osada kolonii",
}
TOWN_KINDS = {"miasto", "część miasta", "osiedle"}

COLUMNS = {
    "identyfikator PRNG": "prng_id",
    "nazwa główna": "name",
    "rodzaj obiektu": "kind",
    "nazwa miejscowości nadrzędnej": "parent",
    "współrzędne prostokątne XY": "xy",
    "województwo": "voivodeship",
    "powiat": "powiat",
    "gmina": "gmina_name",
    "identyfikator gminy": "teryt",
}


def parse_xy(text: str) -> tuple[float, float]:
    """'334494.62 319400.83' -> (easting, northing) in EPSG:2180."""
    x, y = str(text).split()
    return float(x), float(y)


def gmina_label(name: str) -> str:
    """'Pleszew-gmina miejsko-wiejska' -> 'Pleszew'."""
    return re.sub(r"-gmina.*$", "", str(name)).strip()


def read_prng_xlsx(path: Path) -> pd.DataFrame:
    """Read the PRNG localities workbook into a tidy frame (one row per locality)."""
    import openpyxl

    wb = openpyxl.load_workbook(path, read_only=True)
    ws = wb.worksheets[0]
    rows = ws.iter_rows(values_only=True)
    header = list(next(rows))
    idx = {COLUMNS[h]: i for i, h in enumerate(header) if h in COLUMNS}
    records = [{k: r[i] for k, i in idx.items()} for r in rows]
    wb.close()
    return tidy(pd.DataFrame.from_records(records))


def tidy(df: pd.DataFrame) -> pd.DataFrame:
    xy = df["xy"].map(parse_xy)
    out = pd.DataFrame({
        "prng_id": df["prng_id"].astype("int64"),
        "name": df["name"].astype(str),
        "kind": df["kind"].astype(str),
        "parent": df["parent"].fillna("").astype(str),
        "x": xy.map(lambda t: t[0]).astype(float),
        "y": xy.map(lambda t: t[1]).astype(float),
        "voivodeship": df["voivodeship"].astype(str),
        "powiat": df["powiat"].astype(str),
        "gmina": df["gmina_name"].map(gmina_label),
        "teryt": df["teryt"].astype(str).str.zfill(7),
    })
    out["rural"] = out["kind"].isin(RURAL_KINDS)
    out["town"] = out["kind"].isin(TOWN_KINDS)
    return out


def mass_points(loc: pd.DataFrame) -> pd.DataFrame:
    """Points that carry a gmina's agricultural totals: its rural localities, or its town points if it has none."""
    rural = loc[loc["rural"]]
    missing = sorted(set(loc["teryt"]) - set(rural["teryt"]))
    fallback = loc[loc["teryt"].isin(missing) & loc["town"]]
    pts = pd.concat([rural, fallback], ignore_index=True)
    pts["weight"] = 1.0 / pts.groupby("teryt")["teryt"].transform("size")
    return pts


def gminas(loc: pd.DataFrame) -> pd.DataFrame:
    """One row per gmina: names and the mean position of its rural localities (a farmland centroid)."""
    pts = mass_points(loc)
    g = pts.groupby("teryt").agg(
        gmina=("gmina", "first"), powiat=("powiat", "first"), voivodeship=("voivodeship", "first"),
        x=("x", "mean"), y=("y", "mean"), n_points=("x", "size"),
    )
    g["kind"] = g.index.str[-1].map({"1": "urban", "2": "rural", "3": "urban-rural"})
    return g.reset_index()


def to_lonlat(x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    from pyproj import Transformer

    t = Transformer.from_crs(2180, 4326, always_xy=True)
    lon, lat = t.transform(np.asarray(x, float), np.asarray(y, float))
    return np.asarray(lon), np.asarray(lat)


def to_xy(lon: np.ndarray, lat: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    from pyproj import Transformer

    t = Transformer.from_crs(4326, 2180, always_xy=True)
    x, y = t.transform(np.asarray(lon, float), np.asarray(lat, float))
    return np.asarray(x), np.asarray(y)
