"""Available connection capacity for generation published by the distribution system operators (DSOs).

Under art. 7(8l) of the Polish Energy Law the DSOs publish, at least quarterly, the total available
connection capacity for generation per group of coherent 110 kV nodes. Two of the five large DSOs publish it
as a statutory PDF without reuse restrictions, and only these two are used: PGE Dystrybucja and
Energa-Operator. Enea Operator and Tauron Dystrybucja publish per-substation values only in interactive maps
whose terms forbid copying the database; Stoen Operator covers Warsaw only. A CSV in the same shape
(``dso, group_id, group_name, station, lat, lon, available_mw``) can be passed for any other operator.

The values belong to a whole group of nodes and are shared by everything connected in it. The station
names are geocoded to PRNG localities, so a station sits at the locality it is named after, not at its
exact position.
"""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd

# words that name a part of town or a role, dropped when looking a station up as a locality
SUFFIXES = {
    "strefa", "ec", "ec2", "północ", "południe", "wschód", "zachód", "północny", "południowy", "centrum",
    "centralna", "przemysłowa", "miasto", "nowe", "stare", "główna", "gpz", "rpz", "i", "ii", "iii",
}
DSO_VOIVODESHIPS = {
    "PGE": {"podlaskie", "warmińsko-mazurskie", "mazowieckie", "łódzkie", "świętokrzyskie", "lubelskie",
            "podkarpackie", "małopolskie"},
    "Energa": {"zachodniopomorskie", "pomorskie", "warmińsko-mazurskie", "kujawsko-pomorskie", "mazowieckie",
               "łódzkie", "wielkopolskie", "dolnośląskie"},
}


def norm(name: str) -> str:
    """Case, hyphen and spacing insensitive key: 'Połczyn-Zdrój' and 'Połczyn Zdrój' -> 'połczyn zdrój'."""
    return " ".join(str(name).lower().replace("-", " ").split())


YEARS = [f"mw_{y}" for y in range(2026, 2032)]


def _mw(text: str) -> float:
    return float(text.replace(",", "."))


def _cells(row) -> list[str]:
    return [(c or "").replace("\n", " ").strip() for c in row]


def split_stations(text: str) -> list[tuple[str, bool]]:
    """'Sejny, Hańcza, Lipińskie Małe*' -> [('Sejny', False), ('Hańcza', False), ('Lipińskie Małe', True)].

    The flag marks stations the DSO does not own (an asterisk in the publication)."""
    out = []
    for part in re.split(r",\s*", text.replace("\n", " ")):
        part = " ".join(part.split())
        if part:
            out.append((part.rstrip("*").strip(), part.endswith("*")))
    return out


def parse_pge(path: Path) -> tuple[pd.DataFrame, dict]:
    """Table 0.1 (generation) of the PGE Dystrybucja publication: one row per group."""
    import pdfplumber

    rows, meta = [], {"dso": "PGE"}
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            text = page.extract_text() or ""
            if m := re.search(r"stan na ([\d.]+)", text):
                meta["as_of"] = m.group(1)
            if "Tabela 0.1" not in text:
                continue
            for table in page.extract_tables():
                for r in table:
                    c = _cells(r)
                    if c and c[0].isdigit() and len(c) >= 9:
                        rows.append({"group_id": int(c[0]), "group_name": c[1], "stations": c[2],
                                     **dict(zip(YEARS, map(_mw, c[3:9]), strict=True))})
    return pd.DataFrame(rows).drop_duplicates("group_id"), meta


def parse_energa(path: Path) -> tuple[pd.DataFrame, dict]:
    """Tables 2.1 (stations of each group) and 2.3 (capacity) of the Energa-Operator publication."""
    import pdfplumber

    groups, values, meta = {}, {}, {"dso": "Energa"}
    branch = ""
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            text = page.extract_text() or ""
            if m := re.search(r"(?:stan na (?:dzień )?|na dzień )(\d{2}\.\d{2}\.\d{4})", text, re.I):
                meta.setdefault("as_of", m.group(1))
            is_21, is_23 = "Tabela 2.1" in text, "Tabela 2.3" in text
            if not (is_21 or is_23):
                continue
            for table in page.extract_tables():
                for r in table:
                    c = _cells(r)
                    if not c:
                        continue
                    if c[0].startswith("ENERGA-OPERATOR S.A. Oddział"):
                        branch = c[0].split("Oddział", 1)[1].strip()
                    elif is_21 and c[0].isdigit() and len(c) >= 3:
                        groups[int(c[0])] = {"group_name": c[1], "stations": c[2], "branch": branch}
                    elif is_23 and c[0].isdigit() and len(c) >= 8:
                        values[int(c[0])] = dict(zip(YEARS, map(_mw, c[2:8]), strict=True))
    rows = [{"group_id": k, **g, **values.get(k, {})} for k, g in sorted(groups.items())]
    return pd.DataFrame(rows), meta


def name_variants(station: str) -> list[str]:
    """Names to try in the gazetteer, from the full station name down to its first word."""
    words = [w for w in re.sub(r"[()]", " ", station).split() if w]
    while words and (words[0].lower() in SUFFIXES or words[0].isupper()):
        words = words[1:]  # 'EC Elbląg' -> 'Elbląg'
    variants = []
    for n in range(len(words), 0, -1):
        cand = " ".join(words[:n])
        if cand and not cand[0].isdigit():
            variants.append(cand)
    trimmed = [w for w in words if w.lower() not in SUFFIXES and not re.fullmatch(r"\d+|RPZ\d*|EC\d*", w)]
    if trimmed:
        variants.insert(1 if variants else 0, " ".join(trimmed))
    seen, out = set(), []
    for v in variants:
        if v.lower() not in seen:
            seen.add(v.lower())
            out.append(v)
    return out


KIND_RANK = {"miasto": 0, "wieś": 1, "osada": 2, "kolonia": 3, "część miasta": 4}


def geocode_stations(groups: pd.DataFrame, dso: str, loc: pd.DataFrame, max_km: float = 100.0) -> pd.DataFrame:
    """One row per station, placed at the PRNG locality of its name.

    Pass 1 keeps names that resolve to one locality in the operator's voivodeships; pass 2 resolves the
    ambiguous ones to the namesake closest to the group's median position, within ``max_km``."""
    voivs = DSO_VOIVODESHIPS.get(dso)
    sub = loc[loc["voivodeship"].isin(voivs)] if voivs else loc
    sub = sub[sub["kind"].isin(KIND_RANK)]
    keys = sub["name"].map(norm)
    by_name = {k: g for k, g in sub.groupby(keys)}
    # towns are also found by the start of their name: 'Starogard' -> 'Starogard Gdański'
    towns = sub[sub["kind"] == "miasto"]
    by_prefix: dict[str, list[int]] = {}
    for i, k in towns["name"].map(norm).items():
        words = k.split()
        for n in range(1, len(words)):
            by_prefix.setdefault(" ".join(words[:n]), []).append(i)
    recs = []
    for _, g in groups.iterrows():
        for station, foreign in split_stations(g["stations"]):
            cands, used = None, None
            for v in name_variants(station):
                hit = by_name.get(norm(v))
                if norm(v) in by_prefix:
                    towns_hit = sub.loc[by_prefix[norm(v)]]
                    hit = towns_hit if hit is None else pd.concat([hit, towns_hit])
                if hit is not None:
                    cands, used = hit, v
                    break
            recs.append({"dso": dso, "group_id": g["group_id"], "group_name": g["group_name"], "station": station,
                         "foreign_owned": foreign, "matched": used, "_cands": cands})
    st = pd.DataFrame(recs)
    st["x"], st["y"], st["teryt"], st["geocode"] = np.nan, np.nan, None, "unmatched"

    def pick(c: pd.DataFrame) -> pd.Series:
        return c.assign(_r=c["kind"].map(KIND_RANK)).sort_values("_r").iloc[0]

    for i, c in st["_cands"].items():
        if c is not None and (len(c) == 1 or (c["kind"] == "miasto").sum() == 1):
            p = pick(c[c["kind"] == "miasto"]) if (c["kind"] == "miasto").sum() == 1 else c.iloc[0]
            st.loc[i, ["x", "y", "teryt", "geocode"]] = [p["x"], p["y"], p["teryt"], "unique"]
    med = st.groupby("group_id")[["x", "y"]].median()
    for i, c in st["_cands"].items():
        if c is None or st.loc[i, "geocode"] == "unique":
            continue
        gid = st.loc[i, "group_id"]
        if gid in med.index and not np.isnan(med.loc[gid, "x"]):
            d = np.hypot(c["x"] - med.loc[gid, "x"], c["y"] - med.loc[gid, "y"])
            j = int(np.argmin(d.to_numpy()))
            if d.iloc[j] <= max_km * 1000:
                p = c.iloc[j]
                st.loc[i, ["x", "y", "teryt", "geocode"]] = [p["x"], p["y"], p["teryt"], "nearest_to_group"]
    # a unique namesake far from the rest of its group is a wrong match
    med = st[st["geocode"] != "unmatched"].groupby("group_id")[["x", "y"]].median()
    far = st.join(med, on="group_id", rsuffix="_m")
    far = np.hypot(far["x"] - far["x_m"], far["y"] - far["y_m"]) > max_km * 1000
    st.loc[far, ["x", "y", "teryt"]] = [np.nan, np.nan, None]
    st.loc[far, "geocode"] = "unmatched"
    return st.drop(columns="_cands")


def stations_with_capacity(groups: pd.DataFrame, stations: pd.DataFrame, year: int = 2026) -> pd.DataFrame:
    col = f"mw_{year}"
    out = stations.merge(groups[["group_id", col]], on="group_id", how="left").rename(columns={col: "available_mw"})
    return out


def read_custom_csv(path: Path) -> pd.DataFrame:
    """Stations of another operator, supplied by the user: dso, group_id, group_name, station, lat, lon, available_mw."""
    from biogas_siting.prng import to_xy

    df = pd.read_csv(path)
    x, y = to_xy(df["lon"].to_numpy(), df["lat"].to_numpy())
    df["x"], df["y"], df["geocode"], df["foreign_owned"], df["matched"] = x, y, "coordinates", False, df["station"]
    df["teryt"] = None
    return df
