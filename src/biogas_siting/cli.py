"""Command line: fetch the open data, run the study, write results/ and docs/.

Usage:
    python -m biogas_siting fetch                 # download inputs into data/ (BDL responses are cached)
    python -m biogas_siting study                 # model, sensitivity, validation -> results/, docs/
    python -m biogas_siting run                   # both
    python -m biogas_siting study --radius 20     # any coefficient of data/assumptions.csv can be overridden
    python -m biogas_siting study --set mobilisation_manure=0.4 --dso-csv my_nodes.csv
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

log = logging.getLogger("biogas_siting")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="biogas_siting", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["fetch", "study", "run"])
    ap.add_argument("--data", type=Path, default=Path("data"), help="raw and processed data (default: data)")
    ap.add_argument("--results", type=Path, default=Path("results"))
    ap.add_argument("--docs", type=Path, default=Path("docs"))
    ap.add_argument("--offline", action="store_true", help="use cached files only")
    ap.add_argument("--radius", type=float, help="collection radius, km (default from assumptions.csv)")
    ap.add_argument("--hex", type=float, default=5.0, help="hexagon spacing, km (default 5)")
    ap.add_argument("--set", action="append", default=[], metavar="KEY=VALUE", help="override a coefficient")
    ap.add_argument("--dso-csv", type=Path, help="extra DSO nodes: dso,group_id,group_name,station,lat,lon,available_mw")
    ap.add_argument("--mc", type=int, default=400, help="Monte Carlo draws (default 400)")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    from biogas_siting import pipeline, prng, report, study
    from biogas_siting import potential as pot

    overrides = {k: float(v) for k, v in (s.split("=", 1) for s in a.set)}
    if a.radius:
        overrides["radius_km"] = a.radius
    p = pot.params(overrides)

    if a.command in ("fetch", "run"):
        pipeline.fetch(a.data, offline=a.offline)
    if a.command in ("study", "run"):
        prep = pipeline.prepare(a.data)
        gm = pipeline.fetch_census(a.data, offline=True)
        names = prng.gminas(prep["loc"])
        inp = pipeline.make_inputs(prep, gm, p, spacing=a.hex * 1000.0, extra_csv=a.dso_csv)
        res = study.run(inp, p, names, mc_draws=a.mc)
        report.write_all(res, inp, prep, names, p, a.results, a.docs)
        s = res["summary"]
        log.info("potential %.0f Mm3 CH4/a, residual %.0f, connectable %.0f MWe",
                 s["totals_m3"]["ch4_total"] / 1e6, s["residual_m3"] / 1e6, s["grid"]["connectable_mwe"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
