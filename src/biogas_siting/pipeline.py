"""The steps: fetch raw files, prepare inputs, run the model, sensitivity and validation, write results."""

from __future__ import annotations

import json
import logging
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from biogas_siting import census, dso, kowr, osm, prg, prng, sensitivity, siting, sources, validate
from biogas_siting import potential as pot
from biogas_siting.bdl import Client

log = logging.getLogger(__name__)
MAX_DOWNLOAD = 50 * 1024 * 1024


def _download(url: str, path: Path) -> Path:
    if path.exists():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    head = requests.head(url, allow_redirects=True, timeout=60)
    size = int(head.headers.get("Content-Length", 0) or 0)
    if size > MAX_DOWNLOAD:
        raise RuntimeError(f"{url} is {size / 1e6:.0f} MB; download it by hand into {path}")
    r = requests.get(url, timeout=300)
    r.raise_for_status()
    path.write_bytes(r.content)
    log.info("downloaded %s (%.1f MB)", path.name, len(r.content) / 1e6)
    return path


def fetch(data: Path, offline: bool = False) -> None:
    """Download every raw input that is not on disk yet (all are below 50 MB)."""
    f = {k: data / v for k, v in sources.FILES.items()}
    if not offline:
        if not f["prng_xlsx"].exists():
            _download(sources.PRNG_URL, f["prng_zip"])
            with zipfile.ZipFile(f["prng_zip"]) as z:
                name = next(n for n in z.namelist() if n.lower().endswith(".xlsx") and "legenda" not in n.lower())
                f["prng_xlsx"].write_bytes(z.read(name))
        _download(sources.KOWR_REGISTER_URL, f["register"])
        _download(sources.KOWR_SUBSTRATES_URL, f["substrates"])
        _download(sources.PGE_URL, f["pge"])
        _download(sources.ENERGA_URL, f["energa"])
        if not f["osm"].exists():
            osm.fetch(f["osm"])
    fetch_census(data, offline=offline)


def fetch_census(data: Path, offline: bool = False) -> pd.DataFrame:
    """PSR 2020 livestock and cereal area per gmina plus voivodeship cereal yields, from the BDL API."""
    out = data / "processed" / "census_gminas.parquet"
    if out.exists():
        return pd.read_parquet(out)
    client = Client(data / sources.FILES["bdl_cache"], offline=offline)
    sel = census.select_variables(client)
    sel.to_csv(data / "processed" / "bdl_variables.csv", index=False)
    series = {row.key: census.gmina_series(client, int(row.id), int(row.year)) for row in sel.itertuples()
              if row.level == "gmina"}
    yrow = sel[sel["key"] == "cereal_yield_dt_ha"].iloc[0]
    yields = census.voivodeship_series(client, int(yrow.id), list(range(2018, 2023)))
    g = census.assemble(series, yields)
    g.index.name = "teryt"
    out.parent.mkdir(parents=True, exist_ok=True)
    g.to_parquet(out)
    log.info("BDL: %d requests, %d gminas", client.requests_made, len(g))
    return g


def prepare(data: Path) -> dict:
    """Parse the raw files into tidy tables in data/processed (cached)."""
    proc = data / "processed"
    proc.mkdir(parents=True, exist_ok=True)
    f = {k: data / v for k, v in sources.FILES.items()}

    p_loc = proc / "prng_localities.parquet"
    if not p_loc.exists():
        prng.read_prng_xlsx(f["prng_xlsx"]).to_parquet(p_loc)
    loc = pd.read_parquet(p_loc)

    p_reg = proc / "kowr_register_private.parquet"
    p_meta = proc / "kowr_register_meta.json"
    if not p_reg.exists():
        reg, meta = kowr.read_register_pdf(f["register"])
        kowr.geocode_sites(reg, loc).to_parquet(p_reg)
        p_meta.write_text(json.dumps(meta), encoding="utf-8")
    reg = pd.read_parquet(p_reg)
    meta = json.loads(p_meta.read_text(encoding="utf-8"))

    subs = kowr.read_substrates_xlsx(f["substrates"])

    p_st = proc / "dso_stations.parquet"
    p_gr = proc / "dso_groups.parquet"
    if not p_st.exists():
        frames, groups = [], []
        for name, parse, path in (("PGE", dso.parse_pge, f["pge"]), ("Energa", dso.parse_energa, f["energa"])):
            g, m = parse(path)
            g["dso"], g["as_of"] = name, m.get("as_of", "")
            groups.append(g)
            frames.append(dso.stations_with_capacity(g, dso.geocode_stations(g, name, loc)))
        pd.concat(frames, ignore_index=True).to_parquet(p_st)
        pd.concat(groups, ignore_index=True).to_parquet(p_gr)
    stations = pd.read_parquet(p_st)
    groups = pd.read_parquet(p_gr)

    lines, osm_ts = osm.read(f["osm"])
    return {"loc": loc, "register": reg, "register_meta": meta, "substrates": subs, "stations": stations,
            "groups": groups, "pipelines": lines, "osm_timestamp": osm_ts, "prg": prepare_prg(data)}


def prepare_prg(data: Path, tolerance: float = 200.0) -> pd.DataFrame | None:
    """Gmina boundaries simplified as a coverage (cached); None when the PRG package is not in data/raw/prg.

    The package is 258 MB, so it is not downloaded automatically: see sources.PRG_URL."""
    import shapely

    out = data / "processed" / "prg_gminas.parquet"
    if out.exists():
        g = pd.read_parquet(out)
        g["geometry"] = shapely.from_wkb(g.pop("wkb").to_numpy())
        return g
    src = data / sources.FILES["prg_zip"]
    if not src.exists():
        log.info("no PRG package in %s: the dashboard is built without the gmina layer", src)
        return None
    g = prg.read_gminas(src)
    g["geometry"] = prg.simplify(list(g["geometry"]), tolerance)
    g.assign(wkb=shapely.to_wkb(np.asarray(g["geometry"], dtype=object))).drop(columns="geometry").to_parquet(out)
    return g


def harmonise_teryt(gm: pd.DataFrame, current: pd.Index) -> pd.DataFrame:
    """Re-key census gminas (6-digit TERYT, see census.assemble) to today's 7-digit codes from PRNG."""
    by6 = pd.Series(current, index=current.str[:6])
    by6 = by6[~by6.index.duplicated(keep=False)]
    key = gm.index.str[:6]
    new = key.map(by6)
    lost = new.isna()
    if lost.any():
        log.warning("%d census gminas have no current TERYT code: %s", lost.sum(), list(gm.index[lost])[:10])
    out = gm[~lost].copy()
    out.index = pd.Index(new[~lost], name="teryt")
    return out


def make_inputs(prep: dict, gm: pd.DataFrame, p: dict, spacing: float = 5000.0, extra_csv: Path | None = None) -> siting.Inputs:
    loc = prep["loc"]
    gm = harmonise_teryt(gm, pd.Index(loc["teryt"].unique()))
    pts = prng.mass_points(loc)
    pts = pts[pts["teryt"].isin(gm.index)].reset_index(drop=True)
    st = prep["stations"]
    if extra_csv is not None:
        st = pd.concat([st, dso.read_custom_csv(extra_csv)], ignore_index=True)
    use = kowr.manure_use(prep["substrates"], 2025, p)
    lines_xy = osm.project(prep["pipelines"])
    return siting.Inputs(
        gminas=gm, points=pts, settlements=loc[["x", "y"]].to_numpy(),
        plants=prep["register"][["x", "y", "biogas_m3", "geocode"]], plant_manure_ch4=use["ch4_m3_total"],
        stations=st[st["geocode"] != "unmatched"], pipeline_pts=osm.densify(lines_xy), spacing=spacing,
        extra={"manure_use": use, "pipeline_km": osm.length_km(lines_xy)})
