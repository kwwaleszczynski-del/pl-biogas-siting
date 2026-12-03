# Untapped agricultural biogas potential in Poland, and where it can connect to the grid

[![tests](https://github.com/kwwaleszczynski-del/pl-biogas-siting/actions/workflows/ci.yml/badge.svg)](https://github.com/kwwaleszczynski-del/pl-biogas-siting/actions/workflows/ci.yml)

**Interactive map - potential per hexagon and per gmina, existing plants, DSO nodes, gas pipelines, score and a ranking of gminas:
[kwwaleszczynski-del.github.io/pl-biogas-siting](https://kwwaleszczynski-del.github.io/pl-biogas-siting/)**

Poland has a large livestock sector and few agricultural biogas plants: 217 installations with 192 MWe in the
register of the National Support Centre for Agriculture (KOWR) on 20.10.2026, most of them digesting
food-industry residues rather than manure. This project asks two questions on open data only:

1. **Where is the untapped substrate?** Manure of cattle, pigs and poultry and the cereal straw that can be
   removed sustainably, per gmina from the 2020 Agricultural Census, turned into methane with coefficients
   that each have a source and a tested range, summed over a 15 km collection radius around every 5 km
   hexagon of the country, minus what the existing plants already take.
2. **How much of it has workable grid access?** For electricity, against the available connection capacity
   that the distribution system operators (DSOs) must publish per group of 110 kV nodes; for biomethane,
   against the gas pipelines mapped in OpenStreetMap and the density of the gas distribution network per gmina.

The sites are scored and ranked, and the score is checked against the plants that exist: do they sit where the
model sees potential, and does that survive a spatial cross-validation?

## Key results

**1. The farm-residue potential is about 2.2 billion m3 of methane a year - 80 PJ, or 1.1 GW of gas engines at
8,000 full-load hours - and half of it is straw.** Manure itself gives 1,124 million m3 a year (cattle 759, pigs
151, poultry 213). Cereal straw gives 1,112 million m3: 639 million m3 as the bedding that reaches the digester
inside solid cattle and pig manure, and 473 million m3 collected from the fields. Manure as it leaves the farm,
with its bedding, is 1,763 million m3. All MWe figures in this README assume 8,000 full-load hours and 40 %
electrical efficiency (one MWe needs about 2.0 million m3 a year); the registered fleet ran about 5,900 hours in
2025, and at that utilisation the same methane would support 35 % more capacity, about 1.5 GW. Drawing all
coefficients at once within their ranges, the national total lies between 1,480 and 3,080 million m3 in 90 % of
the draws; the single largest lever is the share of housed manure that can be mobilised (±26 %). Wielkopolskie,
Mazowieckie and Podlaskie hold 43 % of the potential.

![remaining potential](docs/img/map_residual.png)

![components by voivodeship](docs/img/components.png)

**2. The existing plants digest about 1.4 % of the manure potential.** In 2025 the registered plants digested
1.28 million t of slurry, 0.14 million t of solid manure and 0.06 million t of poultry manure (KOWR), about
24 million m3 of methane, roughly 9 % of the methane they produced; the rest came mostly from distillery
residues, fruit and vegetable residues and food-industry waste. The share is taken of manure as delivered, with
its bedding (1,763 million m3), because the solid manure the plants report contains that straw; against the
excreta alone (1,124 million m3) it is 2.2 %. Even if every registered installation ran entirely on manure, it
would need 475 million m3 of methane a year; within 15 km of the plants there is 308 million m3 (17.5 % of the
manure potential with its bedding), so 167 million m3 would have to come from farther away. Relative to the substrate, plants
are scarce in Podlaskie (11 % of the potential, 6 % of the installations) and Kujawsko-Pomorskie (8 %, 2 %) and
frequent in Warmińsko-Mazurskie and Zachodniopomorskie (7 % and 4 % of the potential, 11 % and 9 % of the
installations).

**3. Electricity: about 58 % of the potential within reach of the published nodes fits into their free
capacity.** 816 MWe of remaining potential lies within 25 km of a geocoded PGE or Energa station;
capped by the free capacity of each node group in 2026, 473 MWe can connect (454-503 MWe for a connection
distance of 5-20 km), and that capacity is also wanted by PV, wind and storage. The constraint bites where the
manure is: 31 node groups with no free capacity have 250 MWe of potential in reach (Ostrołęka 26 MWe, Biała
Podlaska 21 MWe), and the Pisz group has 39 MWe of potential against 5 MW free. The connection with a
curtailment schedule introduced in 2026 is meant for exactly this case (to be verified). Another 287 MWe lies
more than 25 km from every geocoded PGE or Energa station. That is a distance criterion: it is mostly the Enea and
Tauron areas, which publish no reusable data, but it also holds places near PGE or Energa stations whose names
could not be placed.

![potential against free capacity](docs/img/grid_groups.png)

**4. Gas: 61 % of the remaining methane is within 20 km of a pipeline mapped in OpenStreetMap, and 71 % lies in
gminas with a gas distribution network** (GUS, 2024). OpenStreetMap misses most of the distribution grid, so
the first figure is a lower bound; whether the local grid can take biomethane in summer is not in any open data.

**5. Where to look first.** The best-scoring sites cluster in three areas: Żuromin county in northern
Mazowieckie (poultry and pigs), the Krotoszyn - Gostyń - Rawicz area of southern Wielkopolska (cattle, pigs and
poultry) and the Wysokie Mazowieckie - Zambrów dairy belt of Podlaskie. Of the 100 best gminas, 65 have a node
with free capacity within 10 km and 51 a mapped pipeline within 5 km. The ranking hardly moves with the
coefficients (median Spearman correlation with the base ranking 0.994 over 400 draws; 26 gminas stay in the
top 50 in at least 90 % of the draws) or with the collection radius (87 % of the 100 best sites are the same at
10 km and at 20 km).

**6. The existing plants do sit closer to manure than chance, but the score explains little of where they
are.** The gross potential around a hexagon orders the 178 hexagons with a plant above the rest with an AUC of
0.61 (90 % interval 0.57-0.66, from a bootstrap of 50 km blocks, since neighbouring hexagons share most of their
catchment); pigs alone reach 0.64, field straw 0.54, and the null model "number of rural localities nearby" 0.46.
The top 10 % of hexagons hold 19 % of the plant hexagons. A logistic model on cattle, pig and poultry manure and
field straw scores 0.63 with random folds and 0.62 with 100 km spatial blocks or leaving a voivodeship out, so
the signal is not just neighbourhood. What this does and does not prove is discussed under
[Limitations](#limitations).

| Score (all installations) | AUC | 90 % interval (50 km blocks) | plant hexagons in the top 10 % |
|---|---|---|---|
| Manure + straw | 0.61 | 0.57-0.66 | 19 % |
| Manure (excreta, without bedding) | 0.60 | 0.56-0.64 | 19 % |
| Pigs | 0.64 | 0.59-0.67 | 20 % |
| Poultry | 0.59 | 0.55-0.64 | 20 % |
| Cattle | 0.57 | 0.52-0.61 | 17 % |
| Straw, bedding + field | 0.61 | 0.57-0.65 | 17 % |
| Field straw only | 0.54 | 0.49-0.58 | 12 % |
| Rural localities within 15 km (null) | 0.46 | 0.42-0.50 | 3 % |

| Logistic model, cross-validated AUC | random 5-fold | 100 km blocks | leave one voivodeship out |
|---|---|---|---|
| Substrate components | 0.63 | 0.62 | 0.62 |
| Substrates + rurality | 0.64 | 0.63 | 0.64 |
| Rurality only | 0.50 | 0.50 | 0.48 |

![ROC of plant locations](docs/img/validation_roc.png)

![sensitivity of the national total](docs/img/tornado.png)

## Data

| Input | Source | Licence / status | Version used |
|---|---|---|---|
| Cattle, cows, pigs, sows, poultry, chickens; sown area of cereals; per gmina, by location of the holding | GUS Local Data Bank (BDL), 2020 Agricultural Census (PSR 2020), API | CC BY 4.0 | census of 2020 |
| Cereal yields per voivodeship, mean 2018-2022 | GUS BDL, crop production | CC BY 4.0 | 2018-2022 |
| Gas distribution network, km per 100 km2, per gmina | GUS BDL, municipal infrastructure | CC BY 4.0 | 2024 |
| 124,240 localities with coordinates and gmina code | GUGiK, State Register of Geographical Names (PRNG) | free use | export of 26.10.2026 |
| Gmina boundaries and areas (2,479 gminas) | GUGiK, State Register of Boundaries (PRG), national GML package (258 MB) | free use | 27.10.2026 |
| Agricultural biogas installations: place, biogas and biomethane capacity, MWe | KOWR register of agricultural biogas producers (PDF) | public register | 20.10.2026 |
| Substrates used by the plants, tonnes per type and year | KOWR, data on producers' activity (XLSX) | public | 2011-2025, as of 20.03.2026 |
| Available connection capacity for generation per group of 110 kV nodes, with the stations of each group | PGE Dystrybucja and Energa-Operator, statutory publications under art. 7(8l) Energy Law (PDF) | public, no reuse terms stated | 30.09.2026 and 31.08.2026 |
| Gas pipelines | OpenStreetMap via the Overpass API | ODbL 1.0 | 27.10.2026 |

Raw files stay in `data/` (not in git); `python -m biogas_siting fetch` downloads them (all below 50 MB; the BDL
responses are cached page by page) except the 258 MB PRG package, which is downloaded by hand (see [Run it](#run-it))
and is optional: without it the gmina layer of the map and the gmina areas are left out. The committed `results/`
and `docs/` hold derived numbers only; the gmina boundaries in `docs/gminas.js` are simplified (2,479 polygons,
5.2 million vertices reduced to 0.23 million by coverage simplification at 200 m, so neighbours keep sharing
their edges; the largest area change is 1.9 %). The register
of plants is published without producer names, tax numbers or street addresses: every installation is placed
at the locality of its address.

**Why only two DSOs.** Enea Operator and Tauron Dystrybucja publish per-substation values only in interactive
maps whose terms forbid copying or reusing the database or a substantial part of it without consent; Stoen
Operator covers Warsaw. They are not used. Their areas (Wielkopolska, Lubuskie, most of Zachodniopomorskie, the
south and south-west) appear as "no open DSO data", not as "no grid". Whoever has the right to use other node
data can pass it as a CSV (`--dso-csv`, columns `dso, group_id, group_name, station, lat, lon, available_mw`).

## Method

### Substrate potential per gmina

For every animal category $`a`$ with $`N_a`$ head in the gmina, the volatile solids excreted in housing are

```math
VS_a = N_a \cdot vs_a \cdot 365 \cdot h_a \quad [\mathrm{t\,VS/a}]
```

with $`vs_a`$ the daily excretion and $`h_a`$ the share excreted in housing (not on pasture). Cattle and pig
manure handled as solid manure carries its bedding straw, as in Einarsson & Persson (2017): a share $`s_a`$ of
the housed manure is solid and brings $`b \cdot VS_a`$ of straw VS with it. That straw reaches the digester with
the manure but is straw, not excreta, so it is a component of its own:

```math
CH_4^{\mathrm{manure}} = \sum_a VS_a \cdot m \cdot Y_a, \qquad
CH_4^{\mathrm{bedding}} = \sum_a s_a\,b\,VS_a \cdot m \cdot Y_a \quad [\mathrm{m^3/a}]
```

with $`m`$ the share of housed manure that can be mobilised to a digester and $`Y_a`$ the practical methane
yield of that manure (the bedding is digested with it). The census gives cattle (of which cows), pigs (of which sows), poultry (of which chickens) per gmina, so
the categories are cows, other cattle, sows, other pigs, chickens and other poultry.

Straw: cereal area $`A`$ times the voivodeship yield $`y`$ times the residue-to-crop ratio $`r`$ times the
sustainable removal limit $`R`$ gives the removable straw; the bedding demand $`B`$ of the gmina's own herds is
taken off within the gmina, and a mobilisation share $`m_s`$ of the rest goes to digesters as field straw:

```math
CH_4^{\mathrm{straw}} = \max\!\left(0,\ A\,y\,r\,R\,DM - B\right) m_s \cdot \frac{VS}{DM} \cdot Y_{\mathrm{straw}}
```

Electrical equivalent: $`P = CH_4 \cdot H_i \cdot \eta_{el} / T`$ with the methane heating value
$`H_i = 9.97\ \mathrm{kWh/m^3}`$, engine efficiency $`\eta_{el}`$ and full-load hours $`T`$; one MWe needs about
2.0 million m3 of methane a year.

### From gminas to sites

Each gmina's methane is spread evenly over its rural localities from PRNG (villages, hamlets, colonies; town
points only for gminas with no rural locality). This places the substrate where the farms are and keeps it
out of forests and lakes. Candidate sites are the centres of a hexagon grid with 5 km between centres
(14,853 hexagons with a locality nearby); a site's catchment is the methane of all localities within the
collection radius (15 km, 10-20 km tested). The PRG boundaries give each gmina's area, so the gmina table and
the gmina layer of the map also show the gmina's own potential per km2 (national mean about 7,100 m3 of
methane per km2 and year; Rawicz 82,000).

### Existing plants

The plants reported 1.28 million t of slurry, 0.14 million t of solid manure and 0.06 million t of poultry
manure to KOWR in 2025, out of 7.7 million t of substrates. With the dry matter, VS and yields of Einarsson &
Persson (2017) that is the manure methane the plants already use. It is split among the 217 installations in
proportion to their registered biogas capacity, and each plant takes its share from the localities within the
collection radius, pro rata to what is left there (largest plants first). Plants take manure with its bedding,
so the shares are expressed against that (excreta alone as a second view). As an upper bound, every plant is
also assumed to run entirely on manure: 55 % of its registered annual biogas capacity as methane, taken within
the radius as far as it goes, the rest reported as a shortfall.

### Grid access

**Electricity.** The station names of each node group are placed at the PRNG locality of the same name inside
the DSO's voivodeships (namesakes resolved by the group's other stations; industrial and city-district stations
without a locality name are dropped). A site has *firm* access if a station whose group has at least 1 MW free
lies within 10 km, *flexible* access if a station lies within 10 km but its group has less: since 30.04.2026 a
biogas plant may connect where firm capacity is lacking if it accepts a March-September schedule that
guarantees at least 14 hours a day at full power (art. 7(3ba)-(3bb) Energy Law, as described by Energa-Operator
on 14.10.2026; to be verified). Sites farther than 15 km from every geocoded PGE or Energa station are marked
"no open data": a distance criterion that covers mostly the Enea, Tauron and Stoen areas, but also places near
PGE or Energa stations whose names could not be placed.

The national answer caps the potential by the published capacity: each locality's remaining methane is
assigned to the nearest node within 25 km (collection radius plus connection distance) and, per group, the
electrical equivalent is limited to the group's free capacity in 2026. That capacity is shared with every other
applicant (PV, wind, storage), so the result is an upper bound for biogas.

**Gas.** The share of remaining methane within 20 km (collection radius plus 5 km injection distance) of a
pipeline mapped in OpenStreetMap, and, as a second view, the share in gminas that have any gas distribution
network according to GUS.

### Score and ranking

```math
\mathrm{score} = 100 \cdot \mathrm{rank}_{\%}\!\left(CH_4^{\mathrm{remaining}}\right) \cdot \max(A_{el}, A_{gas})
```

with the percentile rank of the remaining methane in the catchment, $`A_{el}`$ = 1 for firm, 0.5 for flexible
and 0 for no access, and $`A_{gas}`$ = 1 if a mapped pipeline is within 5 km. The ranking lists the best site of
each gmina; it rewards *verified* access, so areas without open DSO data rank only through gas. The ranking table
and `results/ranking_gminas.csv` also carry the remaining methane, so they can be sorted by substrate alone.

### Validation

Every land hexagon is a candidate site; the 178 hexagons holding at least one of the 217 registered
installations are the positives. The score tested is the *gross* catchment potential, before the plants take their share (otherwise
the test would be circular). The area under the ROC curve (AUC) says how well it orders plant hexagons above
the rest, with a 90 % interval from a block bootstrap: hexagons 5 km apart share most of a 15 km catchment, so
whole 50 km blocks (158 of them) are resampled rather than single hexagons. A null model - the number of rural localities within the radius - checks
whether livestock adds anything to "it is rural". A logistic model on cattle, pig and poultry manure and field
straw (the bedding is a fixed share of cattle and pig manure and adds nothing) is cross-validated
with random folds, with 100 km spatial blocks and leaving one voivodeship out: if random folds score much
higher, the model learns neighbourhoods, not substrates.

### Sensitivity

One coefficient at a time between its low and high value (national totals), and a Monte Carlo of 400 joint
draws of all coefficients (uniform within their ranges) for the stability of the gmina ranking: Spearman
correlation with the base ranking and how often each gmina stays in the top 50. The collection radius (10, 20 km),
the connection distance (5, 20 km) and the plants' manure share (KOWR-based vs. 100 %) are varied separately.

## Assumptions

| Coefficient | Value | Range tested | Unit | Source |
|---|---|---|---|---|
| Volatile solids excreted by a cow (the census counts all cows, mostly dairy) (`vs_dairy`) | 4.5 | 3.6 – 5.6 | kg VS/head/day | IPCC 2006 Vol.4 Ch.10 Table 10A-4, Eastern Europe (4.5); Western Europe and Einarsson & Persson 2017 Table 2 use 5.1 |
| Volatile solids excreted by other cattle (`vs_other_cattle`) | 2.7 | 2.2 – 3.2 | kg VS/head/day | IPCC 2006 Table 10A-5, Eastern Europe (2.7); Western Europe 2.6 |
| Volatile solids excreted by a breeding pig (`vs_sows`) | 0.5 | 0.4 – 0.6 | kg VS/head/day | IPCC 2006 Table 10A-8, Eastern Europe (0.5); Einarsson & Persson 2017 Table 2 (0.5) |
| Volatile solids excreted by a fattening pig or piglet (`vs_other_pigs`) | 0.3 | 0.24 – 0.36 | kg VS/head/day | IPCC 2006 Table 10A-7, Eastern Europe (0.3); Einarsson & Persson 2017 Table 2 (0.3) |
| Volatile solids excreted by a chicken (laying hens and broilers together) (`vs_chickens`) | 0.013 | 0.005 – 0.02 | kg VS/head/day | IPCC 2006 Table 10A-9: broilers 0.01, layers 0.02; PSR 2020 does not split chickens by type at gmina level, so the default sits between them; low bound Einarsson & Persson 2017 Table 2 (broilers 0.005) |
| Volatile solids excreted by turkeys, ducks and geese (poultry other than chickens) (`vs_other_poultry`) | 0.045 | 0.02 – 0.07 | kg VS/head/day | IPCC 2006 Table 10A-9: turkeys 0.07, ducks 0.02; the census gives only their total, the default sits between them |
| Share of cow manure excreted in housing (not on pasture) (`housed_dairy`) | 0.82 | 0.7 – 0.95 | fraction | IPCC 2006 Table 10A-4, Eastern Europe: 18 % pasture |
| Share of other cattle manure excreted in housing (`housed_other_cattle`) | 0.8 | 0.65 – 0.95 | fraction | IPCC 2006 Table 10A-5, Eastern Europe: 20 % pasture |
| Share of pig manure excreted in housing (`housed_pigs`) | 1 | 0.75 – 1 | fraction | Assumption: commercial pig production is housed; low bound = IPCC 2006 Tables 10A-7/8 Eastern Europe default (24.7 % pasture) |
| Share of poultry manure excreted in housing (`housed_poultry`) | 1 | 0.9 – 1 | fraction | Assumption: free-range flocks are a small share; low bound 10 % |
| Share of housed cattle manure handled as solid (bedded) manure (`solid_share_cattle`) | 0.73 | 0.5 – 0.9 | fraction | IPCC 2006 Table 10A-4, Eastern Europe: 60 % solid storage of 82 % housed |
| Share of housed pig manure handled as solid (bedded) manure (`solid_share_pigs`) | 0.56 | 0.3 – 0.8 | fraction | IPCC 2006 Table 10A-7, Eastern Europe: 42 % solid storage of 75 % not on pasture |
| Bedding straw VS per unit of excreted VS in solid systems (cattle and pigs) (`bedding_vs_ratio`) | 1 | 0.5 – 1 | ratio | Einarsson & Persson 2017 Table 2: solid manure incl. bedding = 2 x excreted VS |
| Share of housed manure that can realistically be delivered to a digester (farm size; logistics; willingness) (`mobilisation_manure`) | 0.6 | 0.4 – 0.8 | fraction | Assumption; Einarsson & Persson 2017 found about 3/4 of EU manure usable under their constraints, Polish herds are more fragmented (PSR 2020) |
| Practical methane yield of cattle manure in a digester (`ch4_yield_cattle`) | 200 | 150 – 240 | m3 CH4/t VS | Einarsson & Persson 2017 Table 3 (200); high bound = IPCC 2006 Table 10A-4 ultimate yield B0 = 0.24 m3/kg VS |
| Practical methane yield of pig manure (`ch4_yield_pigs`) | 200 | 150 – 300 | m3 CH4/t VS | Einarsson & Persson 2017 Table 3 (200); high bound = 2/3 of IPCC 2006 B0 = 0.45 m3/kg VS |
| Practical methane yield of poultry manure (`ch4_yield_poultry`) | 250 | 190 – 330 | m3 CH4/t VS | Einarsson & Persson 2017 Table 3 (250); high bound = 0.85 x IPCC 2006 B0 = 0.39 m3/kg VS (layers) |
| Practical methane yield of cereal straw (`ch4_yield_straw`) | 200 | 150 – 250 | m3 CH4/t VS | Einarsson & Persson 2017 Table 3 (200, 'rather conservative'); high bound with pretreatment |
| Residue-to-crop ratio of cereals (fresh weight) (`straw_rpr`) | 0.9 | 0.7 – 1.1 | t straw/t grain | Einarsson & Persson 2017 Table 1: wheat 0.9, rye 1.1, barley 0.7, oats 0.8 |
| Maximum sustainable removal of straw from the field (`straw_removal`) | 0.4 | 0.3 – 0.6 | fraction | Einarsson & Persson 2017 Table 4 (40 % base; 30-60 % in the literature they review) |
| Dry matter of straw (`straw_dm`) | 0.85 |  | fraction | Einarsson & Persson 2017 Table 3 |
| Volatile solids per dry matter of straw (`straw_vs_dm`) | 0.9 |  | fraction | Einarsson & Persson 2017 Table 3 |
| Share of removable straw left after bedding that can go to digesters (pretreatment needed; heating, power and mushroom uses) (`mobilisation_straw`) | 0.5 | 0.25 – 0.75 | fraction | Assumption; Polish plants digested 1,274 t of straw in 2025 (KOWR), so this is a potential, not a current use |
| Scaling of the 2018-2022 average cereal yields (weather years) (`cereal_yield_factor`) | 1 | 0.85 – 1.15 | multiplier | Assumption; GUS voivodeship yields ranged by about +-15 % between 2018 and 2022 |
| Methane content of agricultural biogas (`biogas_ch4`) | 0.55 | 0.5 – 0.6 | fraction | Assumption (typical 50-60 %) |
| Dry matter of slurry reported to KOWR (`slurry_dm`) | 0.07 | 0.06 – 0.08 | fraction | Einarsson & Persson 2017 Table 3: cattle 8 %, pig 6 % |
| VS per DM of slurry (`slurry_vs_dm`) | 0.8 |  | fraction | Einarsson & Persson 2017 Table 3 |
| Dry matter of solid manure (`solid_manure_dm`) | 0.2 |  | fraction | Einarsson & Persson 2017 Table 3 |
| VS per DM of solid manure (`solid_manure_vs_dm`) | 0.85 |  | fraction | Einarsson & Persson 2017 Table 3 |
| Dry matter of poultry manure (`poultry_manure_dm`) | 0.5 | 0.3 – 0.7 | fraction | Einarsson & Persson 2017 Table 3: 30 % (liquid) to 70 % (solid) |
| VS per DM of poultry manure (`poultry_manure_vs_dm`) | 0.7 |  | fraction | Einarsson & Persson 2017 Table 3 |
| Lower heating value of methane (35.9 MJ/Nm3) (`ch4_lhv_kwh`) | 9.97 |  | kWh/m3 | Physical constant |
| Electrical efficiency of the gas engine (`eta_el`) | 0.4 | 0.36 – 0.42 | fraction | Derived from KOWR 2025: 1,081 GWh from 482.5 million m3 of biogas = 0.41 at 55 % methane |
| Full-load hours of a new plant (`full_load_hours`) | 8000 | 7000 – 8500 | h/a | Assumption (design value); the 2025 fleet ran about 5,900 h (KOWR 2025 production over the capacity entered in the register by 31.12.2025), at which the same methane supports 35 % more MWe |
| Substrate collection radius around a site (`radius_km`) | 15 | 10 – 20 | km | Einarsson & Persson 2017 Table 4 (15 km base) |
| Distance to a DSO node within which a medium-voltage connection is counted as workable (`dso_max_km`) | 10 | 5 – 20 | km | Assumption |
| Available capacity of the node group that counts as a firm connection (`dso_min_mw`) | 1 |  | MW | Assumption (one reference plant) |
| Distance to a mapped gas pipeline within which biomethane injection is counted as workable (`gas_max_km`) | 5 | 2 – 10 | km | Assumption |

Sources: IPCC (2006) *Guidelines for National Greenhouse Gas Inventories*, Vol. 4, Ch. 10, Annex 10A.2;
Einarsson R., Persson U. M. (2017) *Analyzing key constraints to biogas production from crop residues and
manure in the EU - A spatially explicit model*, PLOS ONE 12(1): e0171001 (CC BY 4.0); KOWR, *Dane dotyczące
działalności wytwórców biogazu rolniczego* (production and substrates 2011-2025, as of 20.03.2026).

## Limitations

- **Census of 2020, counted at the holding's seat.** Herds that grew, shrank or moved since 2020 are not seen,
  and a large farm whose seat is in one gmina but whose barns are in another is placed at the seat. Within a
  gmina the substrate is spread evenly over the rural localities, so one 5,000-head pig farm looks like
  manure in every village of its gmina. The catchment smooths this further.
- **Coarse animal categories.** At gmina level the census gives cows (not dairy cows), sows, chickens (not
  layers and broilers) and "other poultry" (turkeys, ducks, geese together); the coefficients for these mixes
  sit between the IPCC values of their members and are tested over that range.
- **Mobilisation is a single assumption.** How much of the housed manure can really be delivered depends on
  farm size, storage, distance and willingness; it scales every gmina alike, so it moves the totals and not the
  ranking. Small herds are more common in the east and south, so the real potential there is likely lower than
  a uniform factor implies.
- **Bedding is balanced within the gmina.** Each gmina's herds take their bedding from the gmina's own removable
  straw. In 466 gminas the herds need more than that, 1.36 million t of dry matter in total, which in reality comes
  from neighbouring gminas. Nationally it fits (5.92 million t of bedding against 9.81 million t of removable
  straw), but the neighbours' field straw is not reduced: with a national balance, field straw would be 351
  instead of 473 million m3 and the total 2,113 instead of 2,236 million m3.
- **Only manure and straw.** Food-industry residues, which feed most existing plants, energy crops (maize
  silage) and catch crops are not counted. This is the potential of farm residues, not of all substrates.
- **Gminas changed since 2020.** Grabówka and Szczawa, created on 1.01.2025, have no census of their own; their
  2020 herds are in the parent gminas (Supraśl, Kamienica). Gminas whose village became a town are matched on the
  first six digits of the TERYT code.
- **Existing plants placed at their locality**, 41 of them at the post town of a street address; their manure
  use is split by registered capacity, not reported per plant. Micro-installations are not in the register.
- **DSO data: two operators, group level, names not coordinates.** Capacity is published per group of 110 kV
  nodes and shared by all generation; stations are placed at the locality they are named after (about 10 %
  could not be placed). Medium-voltage feeders, where a 0.5-2 MW plant connects, are not published openly at
  all. The Enea, Tauron and Stoen areas have no open data in this analysis; "no open data" on the map and in the
  numbers is a distance to the geocoded PGE and Energa stations, not a drawn operator boundary.
- **Gas: OpenStreetMap is incomplete.** About 6,000 km of pipelines are mapped, while the transmission network
  alone is about 12,100 km (GAZ-SYSTEM, presentation of 2024) and the distribution networks are many times longer.
  The GUS network density per gmina says whether a network exists, not whether it can take biomethane in summer.
- **Validation.** Plants near high potential do not prove that the score finds profitable sites: plants are
  also built where food-industry residues, heat customers, land and a connection happened to be available, and
  hexagons of a dense livestock region share neighbourhoods. The spatial cross-validation and the block
  bootstrap guard against the second; the first is why the test is described as a plausibility check, not as
  proof.

## Legal context (summaries for orientation, to be verified; not legal advice)

- The Director General of KOWR keeps the register of agricultural biogas producers (art. 24(1) of the
  Renewable Energy Sources Act of 20.02.2015, Dz.U. 2026 poz. 68, as cited on the KOWR register page,
  27.10.2026). It covers installations other than micro-installations and biomethane production; producers
  in micro-installations report separately and are not in this study.
- The act of 13.07.2023 on facilitating the preparation and operation of agricultural biogas plants
  (Dz.U. 2023 poz. 1597; consolidated text Dz.U. 2026 poz. 52) is referenced in the register's last column.
- DSOs publish available connection capacity for generation per node group under art. 7(8l) of the Energy Law;
  the values exclude capacity already committed in valid connection conditions and are indicative.
- Biogas connections with a curtailment schedule: art. 7(3ba)-(3bb) of the Energy Law as amended by the act of
  13.03.2026, in force since 30.04.2026, according to Energa-Operator's notice of 14.10.2026.

The legal situation changes often; check the current texts before relying on any of this. This is a portfolio
analysis of open data, not investment advice.

## Run it

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -e ".[dev]"   # Linux/macOS: .venv/bin/python
python -X utf8 -m biogas_siting fetch            # about 320 BDL requests (cached), PRNG 23 MB, PDFs, Overpass
# optional, 258 MB: gmina boundaries for the map layer and the areas
curl -o data/raw/prg/00_jednostki_administracyjne_gml.zip --create-dirs https://opendata.geoportal.gov.pl/prg/granice/00_jednostki_administracyjne_gml.zip
python -X utf8 -m biogas_siting study            # about 3 minutes; writes results/ and docs/
python -X utf8 -m biogas_siting study --radius 20 --set mobilisation_manure=0.4 --results results_alt --docs docs_alt
pytest -q                                        # offline tests on synthetic data
```

The BDL API allows 1000 requests per 12 hours without a key; a free key can be set in the environment variable
`BDL_API_KEY` (it is sent as a header and never stored).

## Repository

- `src/biogas_siting/`: `census.py` (BDL variables), `prng.py` (localities), `prg.py` (gmina boundaries), `kowr.py` (register, substrates),
  `dso.py` (DSO publications, station geocoding), `osm.py` (pipelines), `potential.py` (methane per gmina),
  `spatial.py` (hexagons, catchments, plant subtraction), `siting.py` (access, score, ranking), `validate.py`,
  `sensitivity.py`, `study.py`, `report.py`, `dashboard.py`, `data/assumptions.csv`.
- `results/`: `gminas.csv` (potential per gmina: manure by species, bedding straw, field straw; bedding balance;
  area and potential per km2; Monte Carlo rank band), `ranking_gminas.csv`
  (best site per gmina), `kowr_installations.csv`, `dso_stations.csv`, `dso_groups.csv`,
  `validation_auc.csv`, `validation_cv.csv`, `sensitivity_oat.csv`, `summary.json`.
- `docs/`: the dashboard (`index.html`, `data.js`, `gminas.js`) and the figures of this README.

## Licence and attribution

Code: MIT. Derived data: GUS BDL (CC BY 4.0), GUGiK PRNG and PRG (gmina boundaries, simplified), KOWR, PGE Dystrybucja, Energa-Operator,
© OpenStreetMap contributors (ODbL 1.0; the pipeline layer in `docs/data.js` is a derivative database under
ODbL). Map tiles in the dashboard: © OpenStreetMap contributors.
