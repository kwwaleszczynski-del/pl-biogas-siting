"""Data file for the static dashboard in docs/ (docs/index.html is hand-written and reads docs/data.js)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from biogas_siting import potential as pot
from biogas_siting import prng, spatial

MM3 = 1e6


def _r(a, nd: int) -> list:
    a = np.asarray(a, float)
    return [None if not np.isfinite(v) else (round(float(v), nd) if nd else int(round(float(v)))) for v in a]


def hex_payload(sites: pd.DataFrame, spacing: float, gmina_index: dict) -> dict:
    vx, vy = spatial.hex_vertices(sites["x"].to_numpy(), sites["y"].to_numpy(), spacing)
    lon, lat = prng.to_lonlat(vx.ravel(), vy.ravel())
    poly = np.column_stack([lat, lon]).reshape(len(sites), 12)
    return {
        "poly": [round(float(v), 4) for v in poly.ravel()],
        "score": _r(sites["score"], 0),
        "residual": _r(sites["residual_ch4"] / MM3, 2),
        "gross": _r(sites["gross_ch4_total"] / MM3, 2),
        "cattle": _r(sites["gross_ch4_cattle"] / MM3, 2), "pigs": _r(sites["gross_ch4_pigs"] / MM3, 2),
        "poultry": _r(sites["gross_ch4_poultry"] / MM3, 2), "bedding": _r(sites["gross_ch4_bedding"] / MM3, 2),
        "straw": _r(sites["gross_ch4_straw"] / MM3, 2),
        "mwe": _r(sites["supported_mwe"], 1),
        "power": [None if not np.isfinite(v) else float(v) for v in sites["power_access"]],
        "gas": _r(sites["gas_access"], 0),
        "dnode": _r(sites["dist_node_km"], 1), "dgas": _r(sites["dist_gas_km"], 1),
        "grp": sites["node_group"].fillna("").tolist(), "grpmw": _r(sites["node_group_mw"], 0),
        "g": [gmina_index.get(t, -1) for t in sites["teryt"]],
    }


def write(out: Path, res: dict, inp, prep: dict, names: pd.DataFrame, p: dict, meta: dict) -> Path:
    sites = res["base"]["sites"]
    gm_list = names.reset_index(drop=True)
    gidx = {t: i for i, t in enumerate(gm_list["teryt"])}
    plants = prep["register"].dropna(subset=["x", "y"]).copy()
    plon, plat = prng.to_lonlat(plants["x"].to_numpy(), plants["y"].to_numpy())
    st = inp.stations
    slon, slat = prng.to_lonlat(st["x"].to_numpy(), st["y"].to_numpy())
    pipes = [[round(v, 4) for pair in zip(ln["lat"], ln["lon"], strict=True) for v in pair] for ln in prep["pipelines"]]
    r = res["ranking"]
    # the 300 best gminas by score and the 300 with the most remaining methane, whatever their grid data
    rk = r[r.index.isin(r.head(300).index) | r.index.isin(r.nlargest(300, "residual_ch4").index)]
    data = {
        "meta": meta,
        "spacing_km": inp.spacing / 1000.0,
        "gminas": [[r.teryt, r.gmina, r.powiat, r.voivodeship] for r in gm_list.itertuples()],
        "hex": hex_payload(sites, inp.spacing, gidx),
        "plants": [{"lat": round(float(a), 4), "lon": round(float(o), 4), "mwe": None if pd.isna(r.mwe) else round(float(r.mwe), 3),
                    "biogas": None if pd.isna(r.biogas_m3) else round(float(r.biogas_m3) / MM3, 2),
                    "biomethane": bool(r.biomethane), "year": str(r.entry_date)[-4:], "loc": r.locality or "",
                    "g": gidx.get(r.teryt, -1), "geo": r.geocode}
                   for r, a, o in zip(plants.itertuples(), plat, plon, strict=True)],
        "nodes": [{"lat": round(float(a), 4), "lon": round(float(o), 4), "dso": r.dso, "grp": r.group_name,
                   "mw": None if pd.isna(r.available_mw) else float(r.available_mw), "st": r.station}
                  for r, a, o in zip(st.itertuples(), slat, slon, strict=True)],
        "pipes": pipes,
        "ranking": [{"rank": int(r.Index) + 1, "g": gidx.get(r.teryt, -1), "lat": round(float(la), 4), "lon": round(float(lo), 4),
                     "score": round(float(r.score), 1), "residual": round(r.residual_ch4 / MM3, 2),
                     "mwe": round(r.supported_mwe, 1),
                     "power": None if pd.isna(r.power_access) else float(r.power_access), "gas": int(r.gas_access),
                     "dnode": round(r.dist_node_km, 1), "grpmw": None if pd.isna(r.node_group_mw) else int(r.node_group_mw),
                     "dgas": round(r.dist_gas_km, 1), "own": round(r.own_ch4_total / MM3, 2),
                     "ptop": None if pd.isna(r.p_top) else round(float(r.p_top), 2)}
                    for r, lo, la in zip(rk.itertuples(), *prng.to_lonlat(rk["x"].to_numpy(), rk["y"].to_numpy()),
                                         strict=True)],
    }
    out.mkdir(parents=True, exist_ok=True)
    if prep.get("prg") is not None:
        write_gminas(out, prep["prg"], res, gidx)
    path = out / "data.js"
    path.write_text("window.DATA = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
    return path


def write_gminas(out: Path, prg_gminas: pd.DataFrame, res: dict, gidx: dict) -> Path:
    """docs/gminas.js: simplified PRG boundaries (delta-encoded) with each gmina's own potential."""
    from biogas_siting import prg

    g = res["base"]["gminas"]
    mc = res["mc"]
    rows = []
    for r in prg_gminas.itertuples():
        has = r.teryt in g.index
        tot = float(g.loc[r.teryt, "ch4_total"]) if has else None
        rows.append({
            "g": gidx.get(r.teryt, -1), "area": round(r.area_km2, 1),
            "own": None if tot is None else round(tot / MM3, 3),
            "dens": None if tot is None else int(round(tot / r.area_km2)),
            "c": None if not has else [round(float(g.loc[r.teryt, f"ch4_{k}"]) / MM3, 3) for k in pot.COMPONENTS],
            "ptop": None if r.teryt not in mc.index else round(float(mc.loc[r.teryt, "p_top"]), 2),
            "geo": prg.encode(r.geometry),
        })
    path = out / "gminas.js"
    path.write_text("window.GMINAS = " + json.dumps(rows, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
    return path
