"""Where every input comes from. URLs of the KOWR and DSO publications change with each update; the ones
below are the versions used for the committed results (accessed 27.10.2026)."""

PRNG_URL = "https://opendata.geoportal.gov.pl/prng/PRNG_MIEJSCOWOSCI_XLSX.zip"
PRG_URL = "https://opendata.geoportal.gov.pl/prg/granice/00_jednostki_administracyjne_gml.zip"  # 258 MB, by hand
KOWR_REGISTER_URL = "https://www.gov.pl/attachment/ab91f3dd-c4f4-4651-bbfb-460a1a6af004"  # as of 20.10.2026
KOWR_SUBSTRATES_URL = "https://www.gov.pl/attachment/d9f79d7f-0994-4176-995a-7923e4f1b5c1"  # 2011-2025, as of 20.03.2026
PGE_URL = ("https://pgedystrybucja.pl/content/download/71691b9fb622cdf89306ec0dc0c1ac3d/file/"
           "informacja-o-lacznej-dostepnej-mocy-przylaczeniowej.pdf?inLanguage=pol-PL&version=11&contentId=2208")
ENERGA_URL = ("https://cdn-netpr.pl/file/mediakit/3063621/4a/"
              "informacja_o_wartosci_lacznej_dostepnej_wytworczej_mocy_przylaczeniowej_31_08_2026.pdf")

FILES = {
    "prng_zip": "raw/prng/PRNG_MIEJSCOWOSCI_XLSX.zip",
    "prg_zip": "raw/prg/00_jednostki_administracyjne_gml.zip",
    "prng_xlsx": "raw/prng/PRNG_MIEJSCOWOSCI_XLSX.xlsx",
    "register": "raw/kowr/rejestr_20261020.pdf",
    "substrates": "raw/kowr/substrates_2011_2025.xlsx",
    "pge": "raw/dso/pge_2026-09-30.pdf",
    "energa": "raw/dso/energa_2026-08-31.pdf",
    "osm": "raw/osm/gas_pipelines.json",
    "bdl_cache": "raw/bdl",
}

ATTRIBUTION = [
    ("GUS, Local Data Bank (BDL): 2020 Agricultural Census by gmina, cereal yields", "CC BY 4.0",
     "https://bdl.stat.gov.pl"),
    ("GUGiK, State Register of Geographical Names (PRNG), localities", "free use (GUGiK)",
     "https://www.geoportal.gov.pl/pl/dane/panstwowy-rejestr-nazw-geograficznych-prng/"),
    ("GUGiK, State Register of Boundaries (PRG), gmina boundaries, simplified", "free use (GUGiK)",
     "https://www.geoportal.gov.pl/pl/dane/panstwowy-rejestr-granic"),
    ("KOWR, register of agricultural biogas producers (20.10.2026) and substrates used 2011-2025", "public register",
     "https://www.gov.pl/web/kowr/rejestr-wytworcow-biogazu-rolniczego"),
    ("PGE Dystrybucja, available connection capacity for generation (30.09.2026)", "statutory publication, art. 7(8l) Energy Law",
     "https://pgedystrybucja.pl/przylaczenia/procedury-przylaczeniowe/informacja-o-lacznej-dostepnej-mocy-przylaczeniowej"),
    ("Energa-Operator, available connection capacity for generation (31.08.2026)", "statutory publication, art. 7(8l) Energy Law",
     "https://energa-operator.pl/przylaczenie-do-sieci/informacje-o-stanie-przylaczen"),
    ("OpenStreetMap contributors, gas pipelines via Overpass API", "ODbL 1.0", "https://www.openstreetmap.org/copyright"),
]
