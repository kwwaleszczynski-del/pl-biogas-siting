import numpy as np
import pandas as pd
import pytest

from biogas_siting import potential as pot
from biogas_siting import siting


def world(plant_m3=0.0):
    """Two gminas 60 km apart, one with cows next to a DSO node, one with pigs next to a gas pipeline."""
    gm = pd.DataFrame({"dairy_cows": [2000.0, 0.0], "other_pigs": [0.0, 20000.0], "cereals_ha": [0.0, 0.0],
                       "cereal_yield_t_ha": [5.0, 5.0]}, index=pd.Index(["0000012", "0000022"], name="teryt"))
    for c in pot.ANIMALS:
        if c not in gm:
            gm[c] = 0.0
    pts = pd.DataFrame({"teryt": ["0000012"] * 2 + ["0000022"] * 2,
                        "x": [500_000.0, 502_000.0, 560_000.0, 562_000.0], "y": [500_000.0] * 4, "weight": [0.5] * 4})
    plants = pd.DataFrame({"x": [501_000.0], "y": [500_000.0], "biogas_m3": [1.0]})
    stations = pd.DataFrame({"dso": ["PGE", "PGE"], "group_id": [1, 2], "group_name": ["A", "B"],
                             "x": [500_000.0, 600_000.0], "y": [503_000.0, 700_000.0], "available_mw": [0.5, 20.0]})
    pipe = np.array([[561_000.0, 501_000.0]])
    return siting.Inputs(gminas=gm, points=pts, settlements=pts[["x", "y"]].to_numpy(), plants=plants,
                         plant_manure_ch4=plant_m3, stations=stations, pipeline_pts=pipe, spacing=5000.0)


def test_residual_is_gross_minus_plant_use_and_access_flags():
    p = pot.params()
    base = siting.run(world(0.0), p)
    used = siting.run(world(1e5), p, sites=base["sites"][["x", "y", "teryt"]])
    s0, s1 = base["sites"], used["sites"]
    i = int(np.argmin(np.hypot(s0["x"] - 501_000, s0["y"] - 500_000)))
    assert s0.loc[i, "residual_ch4"] - s1.loc[i, "residual_ch4"] == pytest.approx(1e5, rel=1e-6)
    assert s0.loc[i, "power_access"] == 0.5          # node in reach, but its group has < 1 MW free
    assert s0.loc[i, "gas_access"] == 0.0
    j = int(np.argmin(np.hypot(s0["x"] - 561_000, s0["y"] - 500_000)))
    assert s0.loc[j, "gas_access"] == 1.0
    assert np.isnan(s0.loc[j, "power_access"])      # 58 km from the nearest node: outside the open DSO data
    assert (s0["score"] >= 0).all() and (s0["score"] <= 100).all()


def test_grid_constraint_caps_at_group_capacity():
    p = pot.params()
    base = siting.run(world(0.0), p)
    g = siting.grid_constrained(base["points"], world().stations, p)
    a = g["groups"].set_index("group")
    assert a.loc["PGE:1", "connectable_mwe"] == pytest.approx(min(a.loc["PGE:1", "potential_mwe"], 0.5))
    assert g["potential_mwe_outside"] > 0           # the pig gmina is beyond 25 km of any node
    assert 0 < siting.gas_reachable(base["points"], world().pipeline_pts, p) < 1


def test_override_share_takes_whole_registered_output():
    p = pot.params()
    d = siting.plant_demand(pd.DataFrame({"biogas_m3": [1e6, 3e6]}), 4e5, None, p)
    assert d.tolist() == pytest.approx([1e5, 3e5])
    u = siting.plant_demand(pd.DataFrame({"biogas_m3": [1e6]}), 4e5, 1.0, p)
    assert u[0] == pytest.approx(1e6 * p["biogas_ch4"])
