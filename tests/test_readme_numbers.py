"""The headline numbers in the README must be the ones in the committed results."""

import json
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
README = (ROOT / "README.md").read_text(encoding="utf-8")
S = json.loads((ROOT / "results" / "summary.json").read_text(encoding="utf-8"))


def mm3(x: float) -> str:
    return f"{x / 1e6:,.0f}"


def pct(x: float, nd: int = 1) -> str:
    return f"{100 * x:.{nd}f} %"


def expected() -> list[str]:
    t, use, b, grid = S["totals_m3"], S["plant_use"], S["bedding"], S["grid"]
    auc = pd.read_csv(ROOT / "results" / "validation_auc.csv")
    gross = auc[(auc["plants"] == "all installations") & (auc["score"] == "gross potential (manure + straw)")].iloc[0]
    hours = S["fleet_2025"]["full_load_hours"]
    return [
        f"Manure itself gives {mm3(t['ch4_manure'])} million m3",
        f"cattle {mm3(t['ch4_cattle'])}, pigs\n{mm3(t['ch4_pigs'])}, poultry {mm3(t['ch4_poultry'])}",
        f"Cereal straw gives {mm3(t['ch4_bedding'] + t['ch4_straw'])} million m3: {mm3(t['ch4_bedding'])} million m3",
        f"and {mm3(t['ch4_straw'])} million m3 collected from the fields",
        f"with its bedding, is {mm3(t['ch4_manure_bedded'])} million m3",
        f"ran about {round(hours, -2):,.0f} hours",
        f"support {100 * (S['params']['full_load_hours'] / hours - 1):.0f} % more capacity",
        f"digest about {pct(use['actual_share_of_manure_bedded'])} of the manure potential",
        f"it is {pct(use['actual_share_of_excreta'])}",
        f"would need {mm3(use['all_manure_demand_m3'])} million m3",
        f"there is {mm3(use['all_manure_found_within_radius_m3'])} million m3 ({pct(use['all_manure_share_of_manure_bedded'])}",
        f"so {mm3(use['all_manure_shortfall_m3'])} million m3 would have to come",
        f"{grid['potential_mwe_covered']:.0f} MWe of remaining potential lies within {grid['reach_km']:.0f} km",
        f"{grid['connectable_mwe']:.0f} MWe can connect",
        f"Another {grid['potential_mwe_outside']:.0f} MWe lies",
        f"In {b['gminas_with_deficit']} gminas",
        f"{b['deficit_dm_t'] / 1e6:.2f} million t of dry matter in total",
        f"field straw would be {mm3(b['field_straw_if_balanced_nationally_m3'])}",
        f"AUC of\n{gross['auc']:.2f} (90 % interval {gross['auc_p05']:.2f}-{gross['auc_p95']:.2f}",
        f"whole 50 km blocks ({S['validation']['boot_blocks']} of them)",
    ]


@pytest.mark.parametrize("text", expected())
def test_readme_quotes_results(text):
    assert text in README
