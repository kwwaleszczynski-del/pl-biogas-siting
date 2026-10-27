"""Hexagon grid, dasymetric allocation and transport catchments, all in PUWG 1992 metres (EPSG:2180)."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import sparse
from scipy.spatial import cKDTree

SQRT3 = np.sqrt(3.0)


def hex_centres(xmin: float, ymin: float, xmax: float, ymax: float, spacing: float) -> np.ndarray:
    """Centres of a pointy-top hexagon lattice whose neighbouring centres are ``spacing`` metres apart."""
    r = spacing / SQRT3
    dy = 1.5 * r
    rows = np.arange(np.floor(ymin / dy) - 1, np.ceil(ymax / dy) + 2)
    pts = []
    for j in rows:
        x0 = (j % 2) * spacing / 2.0
        xs = np.arange(np.floor((xmin - x0) / spacing) - 1, np.ceil((xmax - x0) / spacing) + 2) * spacing + x0
        pts.append(np.column_stack([xs, np.full_like(xs, j * dy)]))
    return np.vstack(pts)


def hex_vertices(cx: np.ndarray, cy: np.ndarray, spacing: float) -> tuple[np.ndarray, np.ndarray]:
    """Six vertices of each pointy-top hexagon: arrays of shape (n, 6)."""
    r = spacing / SQRT3
    ang = np.deg2rad(30.0 + 60.0 * np.arange(6))
    return cx[:, None] + r * np.cos(ang)[None, :], cy[:, None] + r * np.sin(ang)[None, :]


def hex_area_km2(spacing: float) -> float:
    r = spacing / SQRT3
    return 1.5 * SQRT3 * r * r / 1e6


def land_hexes(centres: np.ndarray, settlements: np.ndarray, max_dist: float) -> np.ndarray:
    """Boolean mask of the hexagons whose centre has a settlement within ``max_dist`` metres."""
    d, _ = cKDTree(settlements).query(centres, k=1, distance_upper_bound=max_dist)
    return np.isfinite(d)


def assign_nearest(sites: np.ndarray, points: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    d, i = cKDTree(points).query(sites, k=1)
    return i, d


def catchment_matrix(sites: np.ndarray, points: np.ndarray, radius: float) -> sparse.csr_matrix:
    """Sparse 0/1 matrix (sites x points) with 1 where the point lies within ``radius`` of the site."""
    lists = cKDTree(points).query_ball_point(sites, r=radius)
    rows = np.repeat(np.arange(len(sites)), [len(x) for x in lists])
    cols = np.concatenate([np.asarray(x, dtype=np.int64) for x in lists]) if len(rows) else np.empty(0, np.int64)
    return sparse.csr_matrix((np.ones(len(rows)), (rows, cols)), shape=(len(sites), len(points)))


def allocate(values: pd.DataFrame, points: pd.DataFrame, key: str = "teryt") -> pd.DataFrame:
    """Spread gmina totals over that gmina's mass points by their weights (which sum to one per gmina)."""
    v = points[[key, "weight"]].join(values, on=key)
    cols = [c for c in values.columns]
    v[cols] = v[cols].fillna(0.0).mul(v["weight"], axis=0)
    return v[cols]


def subtract_plants(point_values: np.ndarray, points: np.ndarray, plants: np.ndarray, demand: np.ndarray,
                    radius: float) -> tuple[np.ndarray, np.ndarray]:
    """Take each plant's demand from the points within ``radius`` of it, pro rata to what is left there.

    Plants are served largest first; a plant that finds less than it needs takes everything in reach and the
    shortfall is returned (it comes from farther away or from other substrates)."""
    left = point_values.astype(float).copy()
    tree = cKDTree(points)
    shortfall = np.zeros(len(plants))
    for k in np.argsort(-demand):
        if demand[k] <= 0 or not np.isfinite(plants[k]).all():
            continue
        idx = np.asarray(tree.query_ball_point(plants[k], r=radius), dtype=np.int64)
        avail = left[idx].sum() if len(idx) else 0.0
        if avail <= 0:
            shortfall[k] = demand[k]
            continue
        take = min(1.0, demand[k] / avail)
        left[idx] *= 1.0 - take
        shortfall[k] = max(0.0, demand[k] - avail)
    return left, shortfall


def nearest_distance(sites: np.ndarray, targets: np.ndarray) -> np.ndarray:
    if len(targets) == 0:
        return np.full(len(sites), np.inf)
    d, _ = cKDTree(targets).query(sites, k=1)
    return d
