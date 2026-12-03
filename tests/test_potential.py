import numpy as np
import pandas as pd
import pytest

from biogas_siting import potential as pot


def frame(**cols):
    base = {k: [0.0] for k in pot.ANIMALS}
    base.update(cereals_ha=[0.0], cereal_yield_t_ha=[0.0])
    base.update({k: [v] for k, v in cols.items()})
    return pd.DataFrame(base)


def test_assumptions_are_complete_and_sourced():
    a = pot.assumptions()
    assert a["key"].is_unique
    assert (a["low"] <= a["value"]).all() and (a["value"] <= a["high"]).all()
    assert a["source"].str.len().gt(5).all()


def test_one_dairy_cow():
    p = pot.params()
    out = pot.potential(frame(dairy_cows=1.0), p)
    vs = 4.5 * 365 / 1000 * p["housed_dairy"]
    expected = vs * p["mobilisation_manure"] * p["ch4_yield_cattle"]
    assert out["ch4_cattle"].iloc[0] == pytest.approx(expected)               # excreta only
    bedding = vs * p["solid_share_cattle"] * p["bedding_vs_ratio"] * p["mobilisation_manure"] * p["ch4_yield_cattle"]
    assert out["ch4_bedding"].iloc[0] == pytest.approx(bedding)              # the straw in the solid manure
    assert out["ch4_manure_bedded"].iloc[0] == pytest.approx(expected + bedding)
    assert out["ch4_pigs"].iloc[0] == 0 and out["ch4_straw"].iloc[0] == 0
    assert out["bedding_dm"].iloc[0] == pytest.approx(vs * p["solid_share_cattle"] / p["straw_vs_dm"])


def test_poultry_has_no_bedding_straw():
    out = pot.potential(frame(chickens=1000.0), pot.params())
    assert out["bedding_dm"].iloc[0] == 0 and out["ch4_bedding"].iloc[0] == 0
    assert out["ch4_poultry"].iloc[0] > 0


def test_straw_is_reduced_by_bedding_and_never_negative():
    p = pot.params()
    no_animals = pot.potential(frame(cereals_ha=100.0, cereal_yield_t_ha=5.0), p)
    removable = 100 * 5 * p["straw_rpr"] * p["straw_removal"] * p["straw_dm"]
    assert no_animals["straw_removable_dm"].iloc[0] == pytest.approx(removable)
    expected = removable * p["mobilisation_straw"] * p["straw_vs_dm"] * p["ch4_yield_straw"]
    assert no_animals["ch4_straw"].iloc[0] == pytest.approx(expected)
    with_cows = pot.potential(frame(cereals_ha=100.0, cereal_yield_t_ha=5.0, dairy_cows=1000.0), p)
    assert with_cows["ch4_straw"].iloc[0] == 0.0


def test_reference_plant_needs_about_two_million_m3():
    p = pot.params()
    need = 1000 * p["full_load_hours"] / (p["ch4_lhv_kwh"] * p["eta_el"])  # m3 for 1 MWe
    assert pot.mwe(need, p) == pytest.approx(1.0)
    assert 1.8e6 < need < 2.2e6


def test_totals_add_up():
    out = pot.potential(frame(dairy_cows=50, other_pigs=2000, chickens=10000, cereals_ha=300, cereal_yield_t_ha=4.5),
                        pot.params())
    r = out.iloc[0]
    assert r["ch4_total"] == pytest.approx(sum(r[f"ch4_{c}"] for c in pot.COMPONENTS))
    assert r["ch4_manure"] == pytest.approx(r["ch4_cattle"] + r["ch4_pigs"] + r["ch4_poultry"])
    assert np.isclose(pot.pj(1e9, pot.params()), 1e9 * 9.97 * 3.6e-9)


def test_bedding_deficit_is_what_the_gmina_cannot_supply():
    p = pot.params()
    out = pot.potential(frame(cereals_ha=10.0, cereal_yield_t_ha=5.0, dairy_cows=1000.0), p)
    r = out.iloc[0]
    assert r["bedding_deficit_dm"] == pytest.approx(r["bedding_dm"] - r["straw_removable_dm"])
    assert r["ch4_straw"] == 0.0
