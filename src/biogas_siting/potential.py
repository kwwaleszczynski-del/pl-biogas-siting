"""Methane potential per gmina from livestock numbers and cereal areas.

Manure: head counts x volatile solids excreted x share excreted in housing x share that can be mobilised x
practical methane yield. Cattle and pig manure handled as solid manure also carries its bedding straw
(Einarsson & Persson 2017), and that straw is taken out of the straw that is left for digesters.
Straw: cereal area x yield x residue-to-crop ratio x sustainable removal, minus bedding, x mobilisation x
methane yield. Every coefficient comes from ``data/assumptions.csv``.
"""

from __future__ import annotations

from importlib import resources

import numpy as np
import pandas as pd

CATTLE = {"dairy_cows": "dairy", "other_cattle": "other_cattle"}
PIGS = {"sows": "sows", "other_pigs": "other_pigs"}
POULTRY = {"chickens": "chickens", "other_poultry": "other_poultry"}
ANIMALS = {**CATTLE, **PIGS, **POULTRY}
COMPONENTS = ["cattle", "pigs", "poultry", "straw"]


def assumptions() -> pd.DataFrame:
    with resources.files("biogas_siting").joinpath("data/assumptions.csv").open(encoding="utf-8") as f:
        return pd.read_csv(f)


def params(overrides: dict | None = None) -> dict:
    p = dict(zip(assumptions()["key"], assumptions()["value"].astype(float)))
    p.update(overrides or {})
    return p


def _housed(cat: str, p: dict) -> float:
    if cat == "dairy_cows":
        return p["housed_dairy"]
    if cat == "other_cattle":
        return p["housed_other_cattle"]
    if cat in PIGS:
        return p["housed_pigs"]
    return p["housed_poultry"]


def manure(df: pd.DataFrame, p: dict) -> pd.DataFrame:
    """Methane (m3/a) from manure per component and bedding straw demand (t DM/a), one row per input row."""
    out = pd.DataFrame(index=df.index)
    bedding_vs = np.zeros(len(df))
    for comp, cats in (("cattle", CATTLE), ("pigs", PIGS), ("poultry", POULTRY)):
        vs_total = np.zeros(len(df))
        for cat, vs_key in cats.items():
            heads = df[cat].fillna(0.0).to_numpy(float) if cat in df else np.zeros(len(df))
            vs = heads * p[f"vs_{vs_key}"] * 365.0 / 1000.0 * _housed(cat, p)  # t VS/a in housing
            if comp != "poultry":
                share = p["solid_share_cattle"] if comp == "cattle" else p["solid_share_pigs"]
                bed = vs * share * p["bedding_vs_ratio"]
                bedding_vs += bed
                vs = vs + bed
            vs_total += vs
        out[f"vs_{comp}"] = vs_total
        out[f"ch4_{comp}"] = vs_total * p["mobilisation_manure"] * p[f"ch4_yield_{comp}"]
    out["bedding_dm"] = bedding_vs / p["straw_vs_dm"]
    return out


def straw(df: pd.DataFrame, bedding_dm: np.ndarray, p: dict) -> pd.DataFrame:
    """Methane (m3/a) from cereal straw left after sustainable removal limits and bedding."""
    area = df["cereals_ha"].fillna(0.0).to_numpy(float)
    yield_t = df["cereal_yield_t_ha"].fillna(0.0).to_numpy(float) * p["cereal_yield_factor"]
    removable_dm = area * yield_t * p["straw_rpr"] * p["straw_removal"] * p["straw_dm"]
    left_dm = np.clip(removable_dm - bedding_dm, 0.0, None)
    vs = left_dm * p["mobilisation_straw"] * p["straw_vs_dm"]
    return pd.DataFrame({"straw_removable_dm": removable_dm, "straw_left_dm": left_dm,
                         "ch4_straw": vs * p["ch4_yield_straw"]}, index=df.index)


def potential(df: pd.DataFrame, p: dict) -> pd.DataFrame:
    """Per-gmina methane potential (m3 CH4/a) by component, plus totals."""
    m = manure(df, p)
    s = straw(df, m["bedding_dm"].to_numpy(), p)
    out = pd.concat([m, s], axis=1)
    out["ch4_manure"] = out[["ch4_cattle", "ch4_pigs", "ch4_poultry"]].sum(axis=1)
    out["ch4_total"] = out["ch4_manure"] + out["ch4_straw"]
    return out


def mwe(ch4_m3: np.ndarray | float, p: dict) -> np.ndarray | float:
    """Electrical capacity (MW) a plant running ``full_load_hours`` could sustain on this much methane."""
    return np.asarray(ch4_m3) * p["ch4_lhv_kwh"] * p["eta_el"] / p["full_load_hours"] / 1000.0


def pj(ch4_m3: np.ndarray | float, p: dict) -> np.ndarray | float:
    return np.asarray(ch4_m3) * p["ch4_lhv_kwh"] * 3.6e-9
