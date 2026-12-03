"""Results tables, figures for the README and the dashboard data."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.collections import PolyCollection  # noqa: E402

from biogas_siting import dashboard, kowr, prng, sources, spatial  # noqa: E402
from biogas_siting import potential as pot  # noqa: E402
from biogas_siting.study import KOWR_2025_GWH  # noqa: E402

MM3 = 1e6
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e1e0d9"
BLUES = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]
# categorical slots in their validated order: cattle, pigs, poultry (excreta), bedding straw, field straw
CAT = {"cattle": "#2a78d6", "pigs": "#eb6834", "poultry": "#1baf7a", "bedding": "#eda100", "straw": "#e87ba4"}
LABEL = {"cattle": "cattle manure", "pigs": "pig manure", "poultry": "poultry manure",
         "bedding": "bedding straw in solid manure", "straw": "straw from the field"}
MM3_COLS = ("ch4_cattle", "ch4_pigs", "ch4_poultry", "ch4_bedding", "ch4_straw", "ch4_total")


def fleet_2025(prep: dict) -> dict:
    """Full-load hours of the registered fleet in 2025: KOWR production over the capacity entered by 31.12.2025."""
    reg = prep["register"]
    year = pd.to_numeric(reg["entry_date"].astype(str).str[-4:], errors="coerce")
    mw = float(reg.loc[year <= 2025, "mwe"].sum())
    return {"gwh": KOWR_2025_GWH, "mwe_registered_by_2025": mw, "full_load_hours": KOWR_2025_GWH * 1000.0 / mw}


def meta(res: dict, inp, prep: dict, p: dict) -> dict:
    s = res["summary"]
    tot = s["totals_m3"]
    reg = prep["register"]
    st = prep["stations"]
    use = s["plant_use"]
    fleet = fleet_2025(prep)
    return {
        "radius_km": p["radius_km"], "dso_max_km": p["dso_max_km"], "gas_max_km": p["gas_max_km"], "dso_year": 2026,
        "full_load_hours": p["full_load_hours"],
        "total_mm3": tot["ch4_total"] / MM3, "total_pj": float(pot.pj(tot["ch4_total"], p)),
        "total_mwe": float(pot.mwe(tot["ch4_total"], p)), "manure_mm3": tot["ch4_manure"] / MM3,
        "bedding_mm3": tot["ch4_bedding"] / MM3, "field_straw_mm3": tot["ch4_straw"] / MM3,
        "fleet_hours": fleet["full_load_hours"],
        "plant_manure_mm3": use["actual_m3"] / MM3,
        "plant_share_pct": 100 * use["actual_share_of_manure_bedded"],
        "plant_share_excreta_pct": 100 * use["actual_share_of_excreta"],
        "n_plants": int(len(reg)), "plant_mwe": float(reg["mwe"].sum()),
        "connectable_mwe": s["grid"]["connectable_mwe"], "covered_mwe": s["grid"]["potential_mwe_covered"],
        "reach_km": s["grid"]["reach_km"],
        "available_mw": float(prep["groups"]["mw_2026"].sum()), "gas_share_pct": 100 * s["gas_share_osm"],
        "pipeline_km": inp.extra["pipeline_km"],
        "mm3_per_mwe": 1000 * p["full_load_hours"] / (p["ch4_lhv_kwh"] * p["eta_el"]) / MM3,
        "n_nodes": int((st["geocode"] != "unmatched").sum()), "n_nodes_total": int(len(st)),
        "attribution": [list(a) for a in sources.ATTRIBUTION], "built": dt.date.today().isoformat(),
    }


def write_results(res: dict, inp, prep: dict, names: pd.DataFrame, p: dict, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    g = res["base"]["gminas"]
    gm = names.set_index("teryt")[["gmina", "powiat", "voivodeship", "kind"]].join(g, how="right")
    keep = ["gmina", "powiat", "voivodeship", "kind", "dairy_cows", "other_cattle", "sows", "other_pigs", "chickens",
            "other_poultry", "cereals_ha", "cereal_yield_t_ha", "gas_km_per_100km2",
            *MM3_COLS, "bedding_dm", "straw_removable_dm", "bedding_deficit_dm"]
    gm = gm[[c for c in keep if c in gm]].copy()
    for c in MM3_COLS:
        gm[c] = (gm[c] / MM3).round(4)
    gm = gm.rename(columns={c: c + "_mm3" for c in MM3_COLS})
    gm = gm.rename(columns={c: c.replace("_dm", "_dm_t") for c in ("bedding_dm", "straw_removable_dm", "bedding_deficit_dm")})
    if prep.get("prg") is not None:
        gm = gm.join(prep["prg"].set_index("teryt")["area_km2"])
        gm["ch4_m3_per_km2"] = (gm["ch4_total_mm3"] * MM3 / gm["area_km2"]).round(0)
    gm = gm.join(res["mc"][["p_top", "rank_p05", "rank_p50", "rank_p95"]])
    gm.sort_values("ch4_total_mm3", ascending=False).to_csv(out / "gminas.csv", float_format="%.4g")

    rk = res["ranking"].copy()
    lon, lat = prng.to_lonlat(rk["x"].to_numpy(), rk["y"].to_numpy())
    rk.insert(1, "lat", np.round(lat, 4))
    rk.insert(2, "lon", np.round(lon, 4))
    for c in ("residual_ch4", "own_ch4_manure", "own_ch4_bedding", "own_ch4_straw", "own_ch4_total"):
        rk[c] = rk[c] / MM3
    rk = rk.rename(columns={"residual_ch4": "residual_ch4_mm3", "own_ch4_manure": "own_manure_mm3",
                            "own_ch4_bedding": "own_bedding_straw_mm3", "own_ch4_straw": "own_field_straw_mm3",
                            "own_ch4_total": "own_total_mm3"})
    rk.drop(columns=["x", "y"]).to_csv(out / "ranking_gminas.csv", index=False, float_format="%.4g")

    reg = kowr.public(prep["register"])
    lon, lat = prng.to_lonlat(reg["x"].to_numpy(), reg["y"].to_numpy())
    reg = reg.drop(columns=["x", "y"]).assign(lat=np.round(lat, 4), lon=np.round(lon, 4))
    reg.to_csv(out / "kowr_installations.csv", index=False)

    st = prep["stations"].copy()
    ok = st["geocode"] != "unmatched"
    lon, lat = prng.to_lonlat(st["x"].fillna(0).to_numpy(), st["y"].fillna(0).to_numpy())
    st["lat"], st["lon"] = np.where(ok, np.round(lat, 4), np.nan), np.where(ok, np.round(lon, 4), np.nan)
    st[["dso", "group_id", "group_name", "station", "foreign_owned", "matched", "geocode", "teryt", "lat", "lon",
        "available_mw"]].to_csv(out / "dso_stations.csv", index=False)
    res["grid_groups"].sort_values("potential_mwe", ascending=False).to_csv(out / "dso_groups.csv", index=False,
                                                                           float_format="%.4g")

    res["oat"].to_csv(out / "sensitivity_oat.csv", index=False, float_format="%.4g")
    res["validation"]["auc"].to_csv(out / "validation_auc.csv", index=False, float_format="%.4g")
    res["validation"]["cv"].to_csv(out / "validation_cv.csv", index=False, float_format="%.4g")

    s = dict(res["summary"])
    s["validation"] = {k: v for k, v in res["validation"].items() if k in ("n_positive", "n_sites", "plants_outside_land", "coef",
                                                                       "boot_block_km", "boot_blocks")}
    s["register"] = prep["register_meta"]
    s["fleet_2025"] = fleet_2025(prep)
    s["register_geocode"] = prep["register"]["geocode"].value_counts().to_dict()
    geo = prep["stations"].groupby("dso")["geocode"].value_counts().unstack().fillna(0).astype(int)
    s["stations_geocode"] = geo.to_dict("index")
    s["dso_groups"] = {d: {"groups": int(len(x)), "free_mw_2026": float(x["mw_2026"].sum()), "as_of": str(x["as_of"].iloc[0])}
                       for d, x in prep["groups"].groupby("dso")}
    s["osm_timestamp"] = prep["osm_timestamp"]
    s["pipeline_km"] = inp.extra["pipeline_km"]
    s["params"] = p
    s["n_gminas"] = int(len(g))
    s["n_sites"] = int(len(res["base"]["sites"]))
    (out / "summary.json").write_text(json.dumps(s, indent=1, default=float, ensure_ascii=False), encoding="utf-8")


# ---------------------------------------------------------------- figures

def _style(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color("#c3c2b7")
    ax.tick_params(colors=INK2, labelsize=9)
    ax.grid(axis="x", color=GRID, lw=0.6)
    ax.set_axisbelow(True)


def fig_map(res: dict, inp, prep: dict, path: Path, field: str = "residual_ch4", title: str = "") -> None:
    sites = res["base"]["sites"]
    vx, vy = spatial.hex_vertices(sites["x"].to_numpy(), sites["y"].to_numpy(), inp.spacing)
    v = sites[field].to_numpy() / MM3
    pos = v[v > 0]
    br = np.quantile(pos, np.linspace(0, 1, 8)[1:-1])
    k = np.searchsorted(br, v)
    cols = np.array(BLUES)[np.clip(k, 0, 6)]
    cols[v <= 0] = GRID
    fig, ax = plt.subplots(figsize=(7.2, 6.6), dpi=150)
    ax.add_collection(PolyCollection(np.stack([vx, vy], -1), facecolors=cols, edgecolors="none"))
    pl = prep["register"].dropna(subset=["x", "y"])
    ax.scatter(pl["x"], pl["y"], s=10 + 14 * np.sqrt(pl["mwe"].fillna(0.3)), c="#eb6834", edgecolors="white", linewidths=0.8,
               zorder=3, label="registered agricultural biogas plant (KOWR, 20.10.2026)")
    ax.set_xlim(sites["x"].min() - 5000, sites["x"].max() + 5000)
    ax.set_ylim(sites["y"].min() - 5000, sites["y"].max() + 5000)
    ax.set_aspect("equal")
    ax.axis("off")
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in BLUES]
    labels = [f"< {br[0]:.1f}"] + [f"{a:.1f} – {b:.1f}" for a, b in zip(br[:-1], br[1:], strict=True)] + [f"≥ {br[-1]:.1f}"]
    leg = ax.legend(handles, labels, title="Mm³ CH₄/a within radius", loc="lower left", fontsize=7.5, title_fontsize=8,
                    frameon=False)
    ax.add_artist(leg)
    ax.legend(loc="upper left", fontsize=7.5, frameon=False, bbox_to_anchor=(0, 1.02))
    ax.set_title(title, fontsize=10.5, color=INK, loc="left")
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def fig_tornado(oat: pd.DataFrame, path: Path, top: int = 12) -> None:
    w = oat.pivot(index="key", columns="side", values="ch4_total_pct")
    w["span"] = (w["high"] - w["low"]).abs()
    w = w.sort_values("span").tail(top)
    fig, ax = plt.subplots(figsize=(7.2, 0.32 * len(w) + 1.0), dpi=150)
    y = np.arange(len(w))
    ax.barh(y, w["low"], color="#86b6ef", height=0.6, label="coefficient at its low value")
    ax.barh(y, w["high"], color="#184f95", height=0.6, label="coefficient at its high value")
    ax.set_yticks(y, w.index, fontsize=8.5)
    ax.axvline(0, color="#c3c2b7", lw=1)
    ax.set_xlabel("change of the national potential (manure + straw), %", fontsize=9, color=INK2)
    _style(ax)
    ax.legend(fontsize=8, frameon=False, loc="lower right")
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def fig_components(res: dict, names: pd.DataFrame, p: dict, path: Path) -> None:
    g = res["base"]["gminas"].join(names.set_index("teryt")["voivodeship"])
    v = g.groupby("voivodeship")[[f"ch4_{c}" for c in CAT]].sum() / MM3
    v = v.loc[v.sum(axis=1).sort_values().index]
    fig, ax = plt.subplots(figsize=(7.2, 5.4), dpi=150)
    left = np.zeros(len(v))
    for c in CAT:
        ax.barh(v.index, v[f"ch4_{c}"], left=left, color=CAT[c], height=0.65, label=LABEL[c], edgecolor="white",
                linewidth=1)
        left += v[f"ch4_{c}"].to_numpy()
    ax.set_xlabel("methane potential, million m³ per year", fontsize=9, color=INK2)
    ax.tick_params(axis="y", labelsize=8.5)
    _style(ax)
    ax.legend(fontsize=8, frameon=False, ncol=2, loc="lower right")
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def fig_validation(res: dict, path: Path) -> None:
    from biogas_siting.validate import auc

    sites = res["base"]["sites"]
    y = res["validation"]["y"]
    fig, ax = plt.subplots(figsize=(5.2, 4.6), dpi=150)
    for name, s, c in (("manure + straw", sites["gross_ch4_total"], "#2a78d6"),
                       ("rural settlements (null model)", sites["n_points"], "#898781")):
        order = np.argsort(-s.to_numpy(), kind="stable")
        tpr = np.cumsum(y[order]) / y.sum()
        fpr = np.cumsum(~y[order]) / (~y).sum()
        ax.plot(np.r_[0, fpr], np.r_[0, tpr], color=c, lw=2, label=f"{name}, AUC {auc(y, s.to_numpy()):.2f}")
    ax.plot([0, 1], [0, 1], color="#c3c2b7", lw=1, ls="--")
    ax.set_xlabel("share of hexagons without a plant", fontsize=9, color=INK2)
    ax.set_ylabel("share of hexagons with a plant", fontsize=9, color=INK2)
    _style(ax)
    ax.grid(color=GRID, lw=0.6)
    ax.legend(fontsize=8, frameon=False, loc="lower right")
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def fig_grid(groups: pd.DataFrame, path: Path) -> None:
    g = groups.dropna(subset=["available_mw"]).sort_values("potential_mwe", ascending=False)
    fig, ax = plt.subplots(figsize=(6.6, 4.4), dpi=150)
    for d, c in (("PGE", "#2a78d6"), ("Energa", "#eb6834")):
        s = g[g["dso"] == d]
        ax.scatter(s["available_mw"], s["potential_mwe"], s=30, color=c, edgecolors="white", linewidths=1,
                   label=f"{d} node group", zorder=3)
    ymax = g["potential_mwe"].max() * 1.15
    ax.plot([0, ymax], [0, ymax], color="#c3c2b7", lw=1, ls="--", zorder=1)
    ax.text(ymax * 0.5 + 1.5, ymax * 0.47, "potential = free capacity", color=INK2, fontsize=7.5, ha="left")
    box = {"boxstyle": "round,pad=0.1", "fc": "white", "ec": "none", "alpha": 0.85}  # the dashed line crossed a name
    for r in g.head(4).itertuples():
        ax.annotate(r.group_name, (r.available_mw, r.potential_mwe), xytext=(6, 2), textcoords="offset points",
                    fontsize=7.5, color=INK2, bbox=box, zorder=4)
    ax.set_ylim(0, ymax)
    ax.set_xlim(-5, g["available_mw"].max() * 1.05)
    ax.set_xlabel("free connection capacity of the node group in 2026, MW", fontsize=9, color=INK2)
    ax.set_ylabel("remaining biogas potential in reach, MWe", fontsize=9, color=INK2)
    _style(ax)
    ax.grid(color=GRID, lw=0.6)
    ax.legend(fontsize=8, frameon=False, loc="upper right")
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def write_all(res: dict, inp, prep: dict, names: pd.DataFrame, p: dict, results: Path, docs: Path) -> None:
    write_results(res, inp, prep, names, p, results)
    img = docs / "img"
    img.mkdir(parents=True, exist_ok=True)
    fig_map(res, inp, prep, img / "map_residual.png",
            title=f"Remaining manure and straw methane within {p['radius_km']:.0f} km, after existing plants")
    fig_tornado(res["oat"], img / "tornado.png")
    fig_components(res, names, p, img / "components.png")
    fig_validation(res, img / "validation_roc.png")
    fig_grid(res["grid_groups"], img / "grid_groups.png")
    dashboard.write(docs, res, inp, prep, names, p, meta(res, inp, prep, p))
