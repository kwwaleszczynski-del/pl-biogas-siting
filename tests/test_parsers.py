import json

import numpy as np
import pandas as pd
import pytest

from biogas_siting import bdl, dso, kowr, prng

HEADER = ["Lp.", "Numer ewidencyjny", "Data wpisu", "Nazwa przedsiębiorcy", "Adres", "NIP", "Miejsce",
          "Zakres", "Biogaz", "Biometan m3", "Biometan MW", "MWe", "Specustawa"]


def test_register_rows_become_installations():
    rows = [
        HEADER,
        ["1.", "BGR/X1/2011", "01.01.2011 r.", "Firma A", "addr", "123", "ul. Polna 3\n77-220 Koczała\nwoj. pomorskie",
         "Wytwarzanie energii elektrycznej", "9 200 000", "-", "-", "2,126", "Nie"],
        [None, None, None, None, None, None, "Pawłówko\n203/1, obręb Pawłówko\n77-320 Przechlewo\nwoj. pomorskie",
         "Wytwarzanie energii elektrycznej", "3 810 000", "-", "-", "1,021", "Nie"],
        ["2.", "BGR/X2/2012", "23.10.2012 r.", "Firma B", "addr", "456",
         "Strzelin\nul. Ząbkowicka 53\n57-100 Strzelin\nwoj. dolnośląskie",
         "Wytwarzanie energii elektrycznej", "74 613 000", "2 102 400", "2,345", "8,000", "Nie"],
        [None, None, None, None, None, None, None, "Wytwarzanie biometanu z biogazu rolniczego", None, None, None, None, None],
        [None, None, None, None, None, None, None, None, "862 942 681,000", "10 643 400,000", "5,527", "192,495", None],
    ]
    df = kowr.parse_rows(rows)
    assert len(df) == 3
    assert df["reg_no"].tolist() == ["BGR/X1/2011", "BGR/X1/2011", "BGR/X2/2012"]
    assert df["biogas_m3"].tolist() == [9_200_000, 3_810_000, 74_613_000]
    assert df["mwe"].sum() == pytest.approx(11.147)
    assert df["biomethane"].tolist() == [False, False, True]
    assert "_name" in df and "_name" not in kowr.public(df.assign(
        voivodeship="", teryt="", locality="", geocode="", x=0.0, y=0.0)).columns


def test_number_parsing():
    assert kowr.number("9 200 000") == 9_200_000
    assert kowr.number("2,126") == pytest.approx(2.126)
    assert np.isnan(kowr.number("-")) and np.isnan(kowr.number(None))


def test_split_site_finds_precinct_locality_and_post_town():
    s = kowr.split_site("Uniechówek\n431/7, obręb Uniechów\n77-310 Debrzno\nwoj. pomorskie")
    assert s["candidates"] == ["Uniechów", "Uniechówek"]
    assert s["post_town"] == "Debrzno" and s["voivodeship"] == "pomorskie"
    s = kowr.split_site("ul. Polna 3\n77-220 Koczała\nwoj. pomorskie")
    assert s["candidates"] == [] and s["post_town"] == "Koczała"


def test_geocode_prefers_namesake_near_post_town():
    loc = pd.DataFrame({"name": ["Wola", "Wola", "Debrzno"], "kind": ["wieś", "wieś", "miasto"],
                        "voivodeship": ["pomorskie"] * 3, "teryt": ["1", "2", "3"],
                        "x": [0.0, 100_000.0, 99_000.0], "y": [0.0, 0.0, 0.0]})
    reg = pd.DataFrame({"site": ["Wola 5\n77-310 Debrzno\nwoj. pomorskie"]})
    g = kowr.geocode_sites(reg, loc)
    assert g["teryt"].iloc[0] == "2" and g["geocode"].iloc[0] == "locality"


def test_station_names():
    assert dso.split_stations("Sejny, Lipińskie Małe*, Ełk 2 Polna") == [
        ("Sejny", False), ("Lipińskie Małe", True), ("Ełk 2 Polna", False)]
    assert dso.name_variants("Białystok RPZ6")[:2] == ["Białystok RPZ6", "Białystok"]
    assert "Elbląg" in dso.name_variants("EC Elbląg")
    assert dso.norm("Połczyn-Zdrój") == dso.norm("Połczyn  Zdrój")


def test_prng_helpers():
    assert prng.parse_xy("334494.62 319400.83") == (334494.62, 319400.83)
    assert prng.gmina_label("Pleszew-gmina miejsko-wiejska") == "Pleszew"
    lon, lat = prng.to_lonlat(np.array([334494.62]), np.array([319400.83]))
    assert lon[0] == pytest.approx(16.6547, abs=1e-3) and lat[0] == pytest.approx(50.718, abs=1e-3)


def test_bdl_unit_ids_and_offline_cache(tmp_path):
    assert bdl.teryt7("071412865011") == "1465011"
    assert bdl.teryt_voivodeship("011200000000") == "12"
    c = bdl.Client(tmp_path, offline=True)
    with pytest.raises(FileNotFoundError):
        c.get("variables", **{"subject-id": "P1"})
    # a cached page is served without the network
    import hashlib
    query = "format=json&lang=pl&subject-id=P1"
    key = hashlib.sha1(f"variables?{query}".encode()).hexdigest()[:20]
    (tmp_path / f"{key}.json").write_text(json.dumps({"results": [{"id": 1}], "totalRecords": 1}), encoding="utf-8")
    assert c.get("variables", **{"subject-id": "P1"})["results"][0]["id"] == 1


def test_census_codes_follow_town_rights():
    from biogas_siting import census
    from biogas_siting.pipeline import harmonise_teryt

    def ser(d):
        return pd.Series(d, dtype=float)

    series = {k: ser({"0201012": 1.0, "0201022": 2.0}) for k in
              ("cattle_total", "cows", "pigs_total", "sows", "poultry_total", "chickens", "cereals_ha")}
    series["gas_km_per_100km2"] = ser({"0201011": 50.0, "0201023": 20.0})    # 2024 codes: a village got town rights
    g = census.assemble(series, pd.Series({"02": 50.0}))
    assert list(g.index) == ["020101", "020102"]
    assert g.loc["020102", "gas_km_per_100km2"] == 20.0 and g.loc["020102", "cereal_yield_t_ha"] == 5.0
    out = harmonise_teryt(g, pd.Index(["0201011", "0201023"]))
    assert list(out.index) == ["0201011", "0201023"]
    assert out.loc["0201023", "dairy_cows"] == 2.0
