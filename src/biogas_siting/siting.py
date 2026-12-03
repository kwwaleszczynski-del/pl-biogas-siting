"""From gmina potentials to candidate sites: catchments, existing plants, grid access, score and ranking.

Sites are the centres of a hexagon grid. Each gmina's potential is spread over its rural localities (PRNG),
so a catchment sums the potential of the localities within the collection radius. Existing plants take their
manure from the localities around them first. Grid access is read from the DSO node groups (electricity) and
the mapped gas pipelines (biomethane).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from biogas_siting import potential as pot
from biogas_siting import spatial

COMPONENT_COLS = [f"ch4_{c}" for c in pot.COMPONENTS]


@dataclass
class Inputs:
    gminas: pd.DataFrame          # index teryt; livestock heads, cereals_ha, cereal_yield_t_ha (+ optional gas_km, area_km2)
    points: pd.DataFrame          # mass points: teryt, x, y, weight
    settlements: np.ndarray       # all PRNG localities (x, y), used as the land mask
    plants: pd.DataFrame          # x, y, biogas_m3 (registered capacity)
    plant_manure_ch4: float       # methane the plants drew from manure in the reference year (m3/a)
    stations: pd.DataFrame        # dso, group_id, x, y, available_mw (geocoded only)
    pipeline_pts: np.ndarray      # densified gas pipelines (x, y)
    spacing: float = 5000.0
    extra: dict = field(default_factory=dict)


def plant_demand(plants: pd.DataFrame, total_manure_ch4: float, override_share: float | None, p: dict) -> np.ndarray:
    """Manure methane each plant draws: the national total split by registered biogas capacity, or, with
    ``override_share``, that share of each plant's whole registered methane output."""
    cap = plants["biogas_m3"].fillna(0.0).to_numpy(float)
    if override_share is not None:
        return cap * p["biogas_ch4"] * override_share
    return total_manure_ch4 * cap / cap.sum() if cap.sum() > 0 else np.zeros(len(cap))


def build_sites(inp: Inputs) -> pd.DataFrame:
    xy = inp.points[["x", "y"]].to_numpy()
    lo, hi = xy.min(0), xy.max(0)
    centres = spatial.hex_centres(lo[0], lo[1], hi[0], hi[1], inp.spacing)
    land = spatial.land_hexes(centres, inp.settlements, max_dist=inp.spacing * 0.9)
    c = centres[land]
    idx, _ = spatial.assign_nearest(c, xy)
    sites = pd.DataFrame({"x": c[:, 0], "y": c[:, 1], "teryt": inp.points["teryt"].to_numpy()[idx]})
    return sites


def run(inp: Inputs, p: dict, sites: pd.DataFrame | None = None, override_share: float | None = None,
        catch=None) -> dict:
    """Evaluate the whole model for one parameter set. Returns frames for gminas, points and sites."""
    radius = p["radius_km"] * 1000.0
    g = inp.gminas.copy()
    g = g.join(pot.potential(g, p))
    pts = inp.points.reset_index(drop=True)
    pv = spatial.allocate(g[COMPONENT_COLS], pts)
    pxy = pts[["x", "y"]].to_numpy()

    # existing plants take manure, with its bedding straw, from around them; components keep their proportions
    bedded = [f"ch4_{c}" for c in pot.BEDDED]
    manure = pv[bedded].sum(axis=1).to_numpy()
    pl = inp.plants.dropna(subset=["x", "y"])
    demand = plant_demand(pl, inp.plant_manure_ch4, override_share, p)
    left, shortfall = spatial.subtract_plants(manure, pxy, pl[["x", "y"]].to_numpy(), demand, radius)
    keep = np.divide(left, manure, out=np.ones_like(left), where=manure > 0)
    res = pv.copy()
    for c in bedded:
        res[c] = pv[c] * keep
    res["ch4_total"] = res[COMPONENT_COLS].sum(axis=1)
    pv["ch4_total"] = pv[COMPONENT_COLS].sum(axis=1)

    if sites is None:
        sites = build_sites(inp)
    sites = sites.copy()
    sxy = sites[["x", "y"]].to_numpy()
    M = catch if catch is not None else spatial.catchment_matrix(sxy, pxy, radius)
    for c in COMPONENT_COLS + ["ch4_total"]:
        sites[f"gross_{c}"] = M @ pv[c].to_numpy()
    sites["residual_ch4"] = M @ res["ch4_total"].to_numpy()
    sites["residual_manure_ch4"] = M @ res[bedded].sum(axis=1).to_numpy()
    sites["supported_mwe"] = pot.mwe(sites["residual_ch4"].to_numpy(), p)
    sites["n_points"] = np.asarray(M.sum(axis=1)).ravel()

    sites = add_access(sites, inp, p)
    sites["substrate_pct"] = sites["residual_ch4"].rank(pct=True)
    sites["score"] = 100.0 * sites["substrate_pct"] * sites["access"]

    points = pts[["teryt", "x", "y"]].copy()
    points["ch4_total"] = pv["ch4_total"].to_numpy()
    points["residual_ch4"] = res["ch4_total"].to_numpy()
    points["residual_manure_ch4"] = res[bedded].sum(axis=1).to_numpy()
    return {"gminas": g, "points": points, "sites": sites, "plant_demand": demand, "plant_shortfall": shortfall,
            "catch": M}


def add_access(sites: pd.DataFrame, inp: Inputs, p: dict) -> pd.DataFrame:
    sxy = sites[["x", "y"]].to_numpy()
    st = inp.stations.dropna(subset=["x", "y"])
    dmax = p["dso_max_km"] * 1000.0
    d_any = spatial.nearest_distance(sxy, st[["x", "y"]].to_numpy())
    firm = st[st["available_mw"] >= p["dso_min_mw"]]
    d_firm = spatial.nearest_distance(sxy, firm[["x", "y"]].to_numpy())
    # the open DSO data cover the PGE and Energa areas only; farther than 15 km from any of their nodes = unknown
    covered = d_any <= 15_000.0
    power = np.where(d_firm <= dmax, 1.0, np.where(d_any <= dmax, 0.5, 0.0))
    power = np.where(covered, power, np.nan)
    d_gas = spatial.nearest_distance(sxy, inp.pipeline_pts)
    gas = (d_gas <= p["gas_max_km"] * 1000.0).astype(float)
    sites["dist_node_km"] = d_any / 1000.0
    sites["dist_firm_node_km"] = d_firm / 1000.0
    sites["dist_gas_km"] = d_gas / 1000.0
    sites["dso_covered"] = covered
    sites["power_access"] = power
    sites["gas_access"] = gas
    sites["access"] = np.fmax(np.nan_to_num(power, nan=0.0), gas)
    if len(st):
        j, _ = spatial.assign_nearest(sxy, st[["x", "y"]].to_numpy())
        sites["node_group"] = (st["dso"].astype(str) + ":" + st["group_id"].astype(str)).to_numpy()[j]
        sites["node_group_mw"] = st["available_mw"].to_numpy()[j]
    return sites


def grid_constrained(points: pd.DataFrame, stations: pd.DataFrame, p: dict) -> dict:
    """How much of the residual potential fits into the published node-group capacity.

    Each locality's residual methane goes to the nearest geocoded node within collection radius + connection
    distance (a plant near that node could collect it); per group the electrical equivalent is capped at the
    group's available capacity. Localities farther than that from every geocoded PGE or Energa station are
    reported separately: mostly the Enea and Tauron areas, but also places near PGE or Energa stations whose
    names could not be placed."""
    st = stations.dropna(subset=["x", "y"]).reset_index(drop=True)
    reach = (p["radius_km"] + p["dso_max_km"]) * 1000.0
    j, d = spatial.assign_nearest(points[["x", "y"]].to_numpy(), st[["x", "y"]].to_numpy())
    inside = d <= reach
    mw = pot.mwe(points["residual_ch4"].to_numpy(), p)
    grp = (st["dso"].astype(str) + ":" + st["group_id"].astype(str)).to_numpy()[j]
    df = pd.DataFrame({"group": grp, "mwe": mw, "inside": inside})
    per = df[df["inside"]].groupby("group")["mwe"].sum().rename("potential_mwe").to_frame()
    cap = st.assign(group=st["dso"].astype(str) + ":" + st["group_id"].astype(str)).groupby("group").agg(
        dso=("dso", "first"), group_name=("group_name", "first"), available_mw=("available_mw", "first"))
    per = per.join(cap, how="left")
    per["connectable_mwe"] = np.minimum(per["potential_mwe"], per["available_mw"].fillna(0.0))
    return {"groups": per.reset_index(),
            "potential_mwe_covered": float(df.loc[df["inside"], "mwe"].sum()),
            "potential_mwe_outside": float(df.loc[~df["inside"], "mwe"].sum()),
            "connectable_mwe": float(per["connectable_mwe"].sum()),
            "available_mw_total": float(cap["available_mw"].sum())}


def gas_reachable(points: pd.DataFrame, pipeline_pts: np.ndarray, p: dict) -> float:
    """Share of the residual methane within collection radius + injection distance of a mapped pipeline."""
    d = spatial.nearest_distance(points[["x", "y"]].to_numpy(), pipeline_pts)
    w = points["residual_ch4"].to_numpy()
    return float(w[d <= (p["radius_km"] + p["gas_max_km"]) * 1000.0].sum() / w.sum())


def gmina_ranking(sites: pd.DataFrame, gminas: pd.DataFrame, names: pd.DataFrame) -> pd.DataFrame:
    """Best site of each gmina (by score, then residual catchment) next to the gmina's own potential."""
    best = sites.sort_values(["score", "residual_ch4"], ascending=False).drop_duplicates("teryt")
    cols = ["teryt", "x", "y", "residual_ch4", "supported_mwe", "power_access", "gas_access", "access", "score",
            "dist_node_km", "dist_firm_node_km", "dist_gas_km", "node_group", "node_group_mw", "dso_covered"]
    r = best[[c for c in cols if c in best]].merge(names[["teryt", "gmina", "powiat", "voivodeship", "kind"]],
                                                   on="teryt", how="left")
    own = gminas[["ch4_manure", "ch4_bedding", "ch4_straw", "ch4_total"]].rename(columns=lambda c: f"own_{c}")
    r = r.join(own, on="teryt")
    return r.sort_values(["score", "residual_ch4"], ascending=False).reset_index(drop=True)
