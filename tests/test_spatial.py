import numpy as np
import pandas as pd
import pytest
from scipy.spatial import cKDTree

from biogas_siting import spatial


def test_hex_lattice_spacing_and_area():
    c = spatial.hex_centres(0, 0, 50_000, 50_000, 5000)
    d, _ = cKDTree(c).query(c, k=2)
    assert np.allclose(d[:, 1], 5000)
    assert spatial.hex_area_km2(5000) == pytest.approx(21.65, abs=0.01)
    vx, vy = spatial.hex_vertices(np.array([0.0]), np.array([0.0]), 5000)
    assert np.allclose(np.hypot(vx, vy), 5000 / np.sqrt(3))


def test_hexes_tile_the_plane():
    # every point of the area is within one hexagon radius of a centre
    c = spatial.hex_centres(0, 0, 20_000, 20_000, 1000)
    rng = np.random.default_rng(1)
    pts = rng.uniform(2000, 18_000, size=(2000, 2))
    d, _ = cKDTree(c).query(pts)
    assert d.max() <= 1000 / np.sqrt(3) + 1e-6


def test_catchment_matrix_matches_brute_force():
    rng = np.random.default_rng(0)
    pts = rng.uniform(0, 100_000, size=(500, 2))
    sites = rng.uniform(0, 100_000, size=(40, 2))
    v = rng.uniform(0, 10, size=500)
    M = spatial.catchment_matrix(sites, pts, 15_000)
    brute = np.array([v[np.hypot(*(pts - s).T) <= 15_000].sum() for s in sites])
    assert np.allclose(M @ v, brute)


def test_allocate_preserves_gmina_totals():
    points = pd.DataFrame({"teryt": ["a", "a", "a", "b"], "weight": [1 / 3, 1 / 3, 1 / 3, 1.0]})
    values = pd.DataFrame({"v": [9.0, 4.0]}, index=pd.Index(["a", "b"], name="teryt"))
    out = spatial.allocate(values, points)
    assert out.groupby(points["teryt"])["v"].sum().to_dict() == {"a": 9.0, "b": 4.0}


def test_subtract_plants_conserves_mass_and_reports_shortfall():
    pts = np.array([[0, 0], [1000, 0], [50_000, 0]], float)
    v = np.array([10.0, 30.0, 100.0])
    plants = np.array([[500.0, 0.0], [50_000.0, 0.0]])
    demand = np.array([20.0, 150.0])
    left, short = spatial.subtract_plants(v, pts, plants, demand, radius=15_000)
    assert left[:2].sum() == pytest.approx(20.0)            # 20 taken pro rata from 40
    assert left[0] / left[1] == pytest.approx(10 / 30)
    assert left[2] == pytest.approx(0.0) and short[1] == pytest.approx(50.0)
    assert (left >= 0).all()


def test_land_mask_drops_empty_hexes():
    c = np.array([[0, 0], [100_000, 0]], float)
    settlements = np.array([[1000, 0]], float)
    assert spatial.land_hexes(c, settlements, 4000).tolist() == [True, False]
