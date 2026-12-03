"""The full study on prepared inputs: base run, existing-plant scenarios, grid answer, validation, sensitivity."""

from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from biogas_siting import sensitivity, siting, spatial, validate

log = logging.getLogger(__name__)
MM3 = 1e6
BOOT_BLOCK_M = 50_000.0
# KOWR, production of agricultural biogas plants in 2025 (data on producers' activity, as of 20.03.2026)
KOWR_2025_GWH = 1080.969


def plant_sites(sites: pd.DataFrame, plants: pd.DataFrame, spacing: float) -> np.ndarray:
    """Index of the hexagon holding each geocoded plant (-1 if it falls outside the land hexagons)."""
    pl = plants.dropna(subset=["x", "y"])
    i, d = spatial.assign_nearest(pl[["x", "y"]].to_numpy(), sites[["x", "y"]].to_numpy())
    return np.where(d <= spacing / np.sqrt(3), i, -1)


def validation(sites: pd.DataFrame, plants: pd.DataFrame, spacing: float) -> dict:
    idx = plant_sites(sites, plants, spacing)
    y = np.zeros(len(sites), bool)
    y[idx[idx >= 0]] = True
    scores = {
        "gross potential (manure + straw)": sites["gross_ch4_total"],
        "manure (excreta, without bedding)": sites[["gross_ch4_cattle", "gross_ch4_pigs", "gross_ch4_poultry"]].sum(axis=1),
        "cattle": sites["gross_ch4_cattle"], "pigs": sites["gross_ch4_pigs"], "poultry": sites["gross_ch4_poultry"],
        "straw (bedding + field)": sites["gross_ch4_bedding"] + sites["gross_ch4_straw"],
        "field straw (after bedding)": sites["gross_ch4_straw"],
        "rural settlements within radius (null model)": sites["n_points"],
    }
    # sites 5 km apart share most of a 15 km catchment: the interval resamples 50 km blocks, not single sites
    blocks = validate.block_ids(sites["x"].to_numpy(), sites["y"].to_numpy(), BOOT_BLOCK_M)
    # second positive set: only plants placed at the village or town of their address, not at a post town
    loc_only = plants.dropna(subset=["x", "y"])
    loc_only = loc_only[loc_only["geocode"] == "locality"] if "geocode" in loc_only else loc_only
    idx2 = plant_sites(sites, loc_only, spacing)
    y2 = np.zeros(len(sites), bool)
    y2[idx2[idx2 >= 0]] = True
    rows = []
    for plant_set, yy in (("all installations", y), ("placed at their own locality", y2)):
        for name, s in scores.items():
            a, lo, hi = validate.auc_ci(yy, s.to_numpy(), groups=blocks)
            rows.append({"plants": plant_set, "score": name, "n_positive": int(yy.sum()), "auc": a,
                         "auc_p05": lo, "auc_p95": hi,
                         "plants_in_top10pct": validate.top_share(yy, s.to_numpy(), 0.10),
                         "plants_in_top20pct": validate.top_share(yy, s.to_numpy(), 0.20)})
    table = pd.DataFrame(rows)

    feats = ["gross_ch4_cattle", "gross_ch4_pigs", "gross_ch4_poultry", "gross_ch4_straw"]
    X = np.log1p(sites[feats].to_numpy() / MM3)
    Xr = np.column_stack([X, np.log1p(sites["n_points"].to_numpy())])
    rng = np.random.default_rng(0)
    folds = {
        "random 5-fold": rng.integers(0, 5, len(sites)),
        "spatial blocks 100 km, 5 folds": validate.folds_from_groups(
            validate.block_ids(sites["x"].to_numpy(), sites["y"].to_numpy(), 100_000), 5, seed=0),
        "leave one voivodeship out": sites["teryt"].str[:2].astype(int).to_numpy(),
    }
    cv = []
    for model, XX in (("substrates", X), ("substrates + rurality", Xr), ("rurality only", Xr[:, -1:])):
        for fname, f in folds.items():
            pooled, per = validate.cross_validated_auc(XX, y, f)
            cv.append({"model": model, "folds": fname, "auc_pooled": pooled,
                       "auc_fold_median": float(np.median(per)) if per else np.nan,
                       "auc_fold_min": float(np.min(per)) if per else np.nan, "n_folds": len(per)})
    w = validate.logistic_fit((X - X.mean(0)) / X.std(0), y.astype(float))
    return {"auc": table, "cv": pd.DataFrame(cv), "n_positive": int(y.sum()), "n_sites": int(len(y)),
            "plants_outside_land": int((idx < 0).sum()),
            "coef": dict(zip(["intercept"] + feats, map(float, w), strict=True)), "y": y,
            "boot_block_km": BOOT_BLOCK_M / 1000.0, "boot_blocks": int(len(np.unique(blocks)))}


def run(inp: siting.Inputs, p: dict, names: pd.DataFrame, mc_draws: int = 400) -> dict:
    base = siting.run(inp, p)
    sites, M = base["sites"], base["catch"]
    upper = siting.run(inp, p, sites=sites[["x", "y", "teryt"]], override_share=1.0, catch=M)
    g = base["gminas"]

    use = inp.extra["manure_use"]
    totals = {c: float(g[c].sum()) for c in sensitivity.TOTALS}
    resid = float(base["points"]["residual_ch4"].sum())
    resid_upper = float(upper["points"]["residual_ch4"].sum())
    # one denominator for what the plants take: manure as delivered (slurry, and solid manure with its bedding)
    bedded = totals["ch4_manure_bedded"]
    demand_upper = float(upper["plant_demand"].sum())
    short_upper = float(upper["plant_shortfall"].sum())
    plant_use = {
        "denominator": "manure potential with its bedding straw (ch4_manure_bedded)",
        "actual_m3": use["ch4_m3_total"],
        "actual_share_of_manure_bedded": use["ch4_m3_total"] / bedded,
        "actual_share_of_excreta": use["ch4_m3_total"] / totals["ch4_manure"],
        "all_manure_demand_m3": demand_upper,
        "all_manure_found_within_radius_m3": demand_upper - short_upper,
        "all_manure_shortfall_m3": short_upper,
        "all_manure_share_of_manure_bedded": (demand_upper - short_upper) / bedded,
    }
    bedding = {
        "bedding_dm_t": float(g["bedding_dm"].sum()),
        "removable_straw_dm_t": float(g["straw_removable_dm"].sum()),
        "deficit_dm_t": float(g["bedding_deficit_dm"].sum()),
        "gminas_with_deficit": int((g["bedding_deficit_dm"] > 0).sum()),
    }
    # field straw if bedding were balanced nationally instead of within each gmina (it scales with the straw left)
    left_national = max(0.0, bedding["removable_straw_dm_t"] - bedding["bedding_dm_t"])
    bedding["field_straw_if_balanced_nationally_m3"] = totals["ch4_straw"] * left_national / float(g["straw_left_dm"].sum())
    grid = siting.grid_constrained(base["points"], inp.stations, p)
    gas_share = siting.gas_reachable(base["points"], inp.pipeline_pts, p)
    gas_gminas = None
    if "gas_km_per_100km2" in g:
        has_gas = g["gas_km_per_100km2"] > 0
        pts = base["points"].join(has_gas.rename("has_gas"), on="teryt")
        gas_gminas = float(pts.loc[pts["has_gas"].fillna(False).astype(bool), "residual_ch4"].sum() / resid)

    # sensitivity of the siting distances: overlap of the top 100 sites, connectable capacity
    radius = {}
    for r in (10, 20):
        q = {**p, "radius_km": r}
        alt = siting.run(inp, q, sites=sites[["x", "y", "teryt"]])
        radius[r] = {"top100_overlap": sensitivity.site_overlap(sites["score"], alt["sites"]["score"], 100),
                     "residual_ch4_median_site": float(alt["sites"]["residual_ch4"].median())}
    conn = {}
    for d in (5, 20):
        q = {**p, "dso_max_km": d}
        conn[d] = siting.grid_constrained(base["points"], inp.stations, q)["connectable_mwe"]

    oat = sensitivity.one_at_a_time(inp.gminas, p)
    mc, mc_summary = sensitivity.monte_carlo(inp.gminas, p, n=mc_draws)
    val = validation(sites, inp.plants, inp.spacing)
    ranking = siting.gmina_ranking(sites, g, names)
    ranking = ranking.join(mc[["p_top"]], on="teryt")

    summary = {
        "totals_m3": totals, "residual_m3": resid, "residual_upper_bound_m3": resid_upper,
        "plant_manure_ch4_m3": use["ch4_m3_total"], "plant_manure_use": use,
        "plant_shortfall_m3": float(base["plant_shortfall"].sum()), "plant_use": plant_use, "bedding": bedding,
        "grid": {**{k: v for k, v in grid.items() if k != "groups"}, "reach_km": p["radius_km"] + p["dso_max_km"]},
        "gas_share_osm": gas_share,
        "gas_share_gminas_with_network": gas_gminas, "radius_sensitivity": radius,
        "connectable_by_distance": conn, "mc": mc_summary,
    }
    return {"base": base, "upper": upper, "grid_groups": grid["groups"], "oat": oat, "mc": mc,
            "validation": val, "ranking": ranking, "summary": summary}
