"""Gmina-level inputs from the GUS Local Data Bank (BDL, CC BY 4.0).

Livestock and sown areas come from the 2020 Agricultural Census (PSR 2020) by location of the holding, all
holdings ("gospodarstwa rolne ogółem"), which GUS publishes for every gmina. At gmina level the census gives
cattle, of which cows, pigs, of which sows, poultry, of which chickens; nothing finer. Cereal yields are only
published per voivodeship; the 2018-2022 mean is used. The density of the gas distribution network per gmina
(km per 100 km2, 2024) comes from the municipal infrastructure statistics.
"""

from __future__ import annotations

import logging

import pandas as pd

from biogas_siting.bdl import Client, teryt7, teryt_voivodeship

log = logging.getLogger(__name__)

# key, BDL variable id, year, level, name in BDL
VARIABLES = [
    ("cattle_total", 1645219, 2020, "gmina", "PSR 2020 by holding | all holdings | livestock | bydło ogółem (head)"),
    ("cows", 1645220, 2020, "gmina", "PSR 2020 by holding | all holdings | livestock | bydło - krowy (head)"),
    ("pigs_total", 1645221, 2020, "gmina", "PSR 2020 by holding | all holdings | livestock | świnie ogółem (head)"),
    ("sows", 1645222, 2020, "gmina", "PSR 2020 by holding | all holdings | livestock | świnie - lochy na chów (head)"),
    ("poultry_total", 1645223, 2020, "gmina", "PSR 2020 by holding | all holdings | livestock | drób ogółem (head)"),
    ("chickens", 1645224, 2020, "gmina", "PSR 2020 by holding | all holdings | livestock | drób kurzy razem (head)"),
    ("cereals_ha", 1645124, 2020, "gmina", "PSR 2020 by holding | all holdings | sown area | zboża razem (ha)"),
    ("gas_km_per_100km2", 79136, 2024, "gmina", "Networks per 100 km2 | total | sieć gazowa (km per 100 km2)"),
    ("cereal_yield_dt_ha", 4314, 0, "voivodeship", "Crop production | zboża ogółem | plony z 1 ha | ogółem (dt/ha)"),
]
YIELD_YEARS = [2018, 2019, 2020, 2021, 2022]


def select_variables(client: Client | None = None) -> pd.DataFrame:
    return pd.DataFrame(VARIABLES, columns=["key", "id", "year", "level", "name"])


def gmina_series(client: Client, var_id: int, year: int) -> pd.Series:
    d = client.by_variable(var_id, year, unit_level=6)
    d["teryt"] = d["unit_id"].map(teryt7)
    d = d[d["teryt"].str[-1].isin(["1", "2", "3"])]
    return d.set_index("teryt")["value"].astype(float)


def voivodeship_series(client: Client, var_id: int, years: list[int]) -> pd.Series:
    d = client.by_variable(var_id, years, unit_level=3)  # BDL level 3 = voivodeship
    d["voiv"] = d["unit_id"].map(teryt_voivodeship)
    return d.groupby("voiv")["value"].mean()


def assemble(series: dict[str, pd.Series], yields: pd.Series) -> pd.DataFrame:
    """Model inputs per gmina: split the census totals into the model's animal categories.

    Series of different years are joined on the first six TERYT digits: a gmina whose village became a town
    changes only its type digit (rural 2 -> urban-rural 3). The result is indexed by that 6-digit code."""
    g = pd.DataFrame({k: v.groupby(v.index.str[:6]).sum(min_count=1) for k, v in series.items()})
    g.index.name = "teryt6"
    out = pd.DataFrame(index=g.index)
    out["dairy_cows"] = g["cows"]
    out["other_cattle"] = (g["cattle_total"] - g["cows"]).clip(lower=0.0)
    out["sows"] = g["sows"]
    out["other_pigs"] = (g["pigs_total"] - g["sows"]).clip(lower=0.0)
    out["chickens"] = g["chickens"]
    out["other_poultry"] = (g["poultry_total"] - g["chickens"]).clip(lower=0.0)
    out["cereals_ha"] = g["cereals_ha"]
    out["cereal_yield_t_ha"] = out.index.str[:2].map(yields).astype(float) / 10.0  # dt/ha -> t/ha
    if "gas_km_per_100km2" in g:
        out["gas_km_per_100km2"] = g["gas_km_per_100km2"]
    return out.fillna(0.0)
