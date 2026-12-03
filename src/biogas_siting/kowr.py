"""The KOWR register of agricultural biogas producers and the substrates they report.

The register (a PDF table published by the National Support Centre for Agriculture, KOWR) lists every
installation with the place where it operates, its annual biogas capacity, its biomethane capacity and its
installed electrical capacity. Producer names, tax numbers and street addresses are read but never written
out: the public outputs carry the date of entry, the gmina, the locality and the capacities only.
"""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd

POSTCODE = re.compile(r"(\d{2}-\d{3})\s+(.+)")
STREET = re.compile(r"^(ul\.|al\.|pl\.|os\.|aleja|ulica)\s", re.I)
PRECINCT = re.compile(r"obr[ęe]b(?:\s+ewid\.)?\s+([A-ZĄĆĘŁŃÓŚŹŻ][\wąćęłńóśźżĄĆĘŁŃÓŚŹŻ\-]*(?:\s+[A-ZĄĆĘŁŃÓŚŹŻ][\wąćęłńóśźż\-]*)*)")
KIND_ORDER = {"miasto": 0, "wieś": 1, "osada": 2, "kolonia": 3, "kolonia wsi": 3, "osada wsi": 3,
              "przysiółek wsi": 4, "część wsi": 5, "część miasta": 6}


def number(text) -> float:
    """'9 200 000' -> 9200000.0, '2,126' -> 2.126, '-' or empty -> NaN."""
    if text is None:
        return np.nan
    s = str(text).replace("\xa0", " ").replace(" ", "").replace(",", ".").strip()
    if s in ("", "-", "–"):
        return np.nan
    return float(s)


def parse_rows(rows: list[list]) -> pd.DataFrame:
    """Turn the table rows of the register into one record per installation.

    A row with an ordinal number starts a producer; a following row with a place of operation adds another
    installation of the same producer; a row without one only continues the activity text.
    """
    out: list[dict] = []
    producer = None
    for r in rows:
        r = list(r) + [None] * (13 - len(r))
        first = (r[0] or "").strip()
        if first.startswith("Lp"):
            continue
        site, activity = r[6], r[7]
        if first.rstrip(".").isdigit():
            producer = {"lp": int(first.rstrip(".")), "reg_no": (r[1] or "").strip(),
                        "entry_date": (r[2] or "").replace("r.", "").strip(),
                        "_name": (r[3] or "").replace("\n", " ").strip()}
        elif producer is None:
            continue
        elif not site and not activity:
            continue  # the totals row at the end of the table
        if site:
            out.append({**producer, "site": site.strip(), "activity": (activity or "").replace("\n", " "),
                        "biogas_m3": number(r[8]), "biomethane_m3": number(r[9]),
                        "biomethane_mw": number(r[10]), "mwe": number(r[11]),
                        "specustawa": (r[12] or "").strip()})
        elif out and activity:
            last = out[-1]
            last["activity"] += " | " + activity.replace("\n", " ")
            for key, i in (("biogas_m3", 8), ("biomethane_m3", 9), ("biomethane_mw", 10), ("mwe", 11)):
                if np.isnan(last[key]):
                    last[key] = number(r[i])
    df = pd.DataFrame(out)
    df["biomethane"] = df["activity"].str.contains("biometan", case=False) | (df["biomethane_m3"].fillna(0) > 0)
    df["electricity"] = df["mwe"].fillna(0) > 0
    return df


def read_register_pdf(path: Path) -> tuple[pd.DataFrame, dict]:
    import pdfplumber

    rows, meta = [], {}
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            text = page.extract_text() or ""
            m = re.search(r"Stan na dzień:\s*([\d.]+)", text)
            if m:
                meta["as_of"] = m.group(1)
            for key, pat in (("producers", r"Liczba wytwórców\s+(\d+)"), ("installations", r"Liczba instalacji\s+(\d+)")):
                m = re.search(pat, text)
                if m:
                    meta[key] = int(m.group(1))
            for table in page.extract_tables():
                rows.extend(table)
    return parse_rows(rows), meta


def split_site(site: str) -> dict:
    """Split the place of operation into candidate locality names, post town and voivodeship."""
    lines = [s.strip() for s in site.replace("\r", "").split("\n") if s.strip()]
    voiv = ""
    if lines and lines[-1].lower().startswith("woj"):
        voiv = lines.pop().split(".", 1)[-1].strip().lower()
    post_town, before = "", []
    for i, line in enumerate(lines):
        m = POSTCODE.search(line)
        if m:
            post_town = m.group(2).strip()
            before = lines[:i] + ([line[: m.start()].strip(" ,")] if m.start() > 0 else [])
            break
    else:
        before = lines
    candidates: list[str] = []
    for line in before:
        for p in PRECINCT.findall(line):
            candidates.append(p.strip())
    for line in before:
        if not line or STREET.match(line) or line.lower().startswith(("dz.", "działk", "obręb", "obreb", "nr ")):
            continue
        name = re.split(r"\s+\d|,|\s+dz\.|\s+nr\b", line)[0].strip()
        if name and not name[0].isdigit():
            candidates.append(name)
    seen, ordered = set(), []
    for c in candidates:
        if c.lower() not in seen:
            seen.add(c.lower())
            ordered.append(c)
    return {"candidates": ordered, "post_town": post_town, "voivodeship": voiv}


def geocode_sites(reg: pd.DataFrame, loc: pd.DataFrame) -> pd.DataFrame:
    """Place each installation at the PRNG locality named in its address.

    Locality candidates are tried in order (cadastral precinct, first address line); among namesakes in the
    voivodeship the one closest to the post town wins. Without a match the post town is used.
    """
    by_name = {k: g for k, g in loc.groupby(loc["name"].str.lower())}
    res = []
    for _, row in reg.iterrows():
        parts = split_site(row["site"])
        v = parts["voivodeship"]

        def find(name: str, v: str = v) -> pd.DataFrame:
            g = by_name.get(name.lower())
            if g is None:
                return loc.iloc[0:0]
            return g[g["voivodeship"].str.lower() == v] if v else g

        ref = find(parts["post_town"]) if parts["post_town"] else loc.iloc[0:0]
        if len(ref) > 1:
            ref = ref.assign(_k=ref["kind"].map(KIND_ORDER).fillna(9)).sort_values("_k").head(1)
        hit, method = None, "unmatched"
        for cand in parts["candidates"]:
            m = find(cand)
            if len(m):
                m = m.assign(_k=m["kind"].map(KIND_ORDER).fillna(9))
                if len(ref):
                    d = np.hypot(m["x"] - ref["x"].iloc[0], m["y"] - ref["y"].iloc[0])
                    m = m.assign(_d=d).sort_values(["_d", "_k"])
                    if m["_d"].iloc[0] > 30_000:
                        continue
                else:
                    m = m.sort_values("_k")
                hit, method = m.iloc[0], "locality"
                break
        if hit is None and len(ref):
            hit, method = ref.iloc[0], "post_town"
        rec = {"locality": None, "teryt": None, "x": np.nan, "y": np.nan, "geocode": method,
               "voivodeship": v, "post_town": parts["post_town"]}
        if hit is not None:
            rec.update(locality=hit["name"], teryt=hit["teryt"], x=hit["x"], y=hit["y"])
        res.append(rec)
    return pd.concat([reg.reset_index(drop=True), pd.DataFrame(res)], axis=1)


PUBLIC_COLUMNS = ["entry_date", "voivodeship", "teryt", "locality", "geocode", "x", "y",
                  "biogas_m3", "biomethane_m3", "biomethane_mw", "mwe", "electricity", "biomethane", "specustawa"]


def public(reg: pd.DataFrame) -> pd.DataFrame:
    """The columns that may be published: no producer names, tax numbers or street addresses."""
    return reg[PUBLIC_COLUMNS].copy()


# ---------------------------------------------------------------- substrates reported to KOWR

MANURE_SUBSTRATES = {"gnojowica": "slurry", "obornik": "solid_manure", "pomiot ptasi": "poultry_manure"}


def read_substrates_xlsx(path: Path) -> pd.DataFrame:
    """Tonnes of each substrate per year, from the KOWR workbook (one sheet per year)."""
    import openpyxl

    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    recs = []
    for ws in wb.worksheets:
        year = None
        for r in ws.iter_rows(values_only=True):
            if r and isinstance(r[0], str) and (m := re.search(r"w (\d{4}) r", r[0])):
                year = int(m.group(1))
            if year and r and len(r) >= 3 and isinstance(r[1], str) and isinstance(r[2], (int, float)):
                name = r[1].strip()
                if name.lower() != "suma":
                    recs.append({"year": year, "substrate": name, "tonnes": float(r[2])})
    wb.close()
    return pd.DataFrame(recs)


def manure_use(subs: pd.DataFrame, year: int, p: dict) -> dict:
    """Methane the existing plants draw from manure in one year, from reported tonnes and substrate properties."""
    s = subs[subs["year"] == year].copy()
    s["key"] = s["substrate"].str.lower().map(lambda n: next((v for k, v in MANURE_SUBSTRATES.items() if n.startswith(k)), None))
    t = s.groupby("key")["tonnes"].sum()
    ch4 = {
        "slurry": t.get("slurry", 0.0) * p["slurry_dm"] * p["slurry_vs_dm"] * p["ch4_yield_cattle"],
        "solid_manure": t.get("solid_manure", 0.0) * p["solid_manure_dm"] * p["solid_manure_vs_dm"] * p["ch4_yield_cattle"],
        "poultry_manure": (t.get("poultry_manure", 0.0) * p["poultry_manure_dm"] * p["poultry_manure_vs_dm"]
                           * p["ch4_yield_poultry"]),
    }
    return {"year": year, "tonnes": {k: float(t.get(k, 0.0)) for k in MANURE_SUBSTRATES.values()},
            "total_tonnes": float(s["tonnes"].sum()),
            "ch4_m3": {k: float(v) for k, v in ch4.items()}, "ch4_m3_total": float(sum(ch4.values()))}
