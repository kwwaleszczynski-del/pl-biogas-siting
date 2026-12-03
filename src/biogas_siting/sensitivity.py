"""How much do the coefficients matter: one-at-a-time swings of the national totals and a Monte Carlo of the
gmina ranking.

A coefficient that scales every gmina alike (mobilisation, methane yield of all manure) moves the totals but
not the ranking; species-specific ones (poultry against cattle VS, the straw chain) move both. The Monte
Carlo draws every coefficient uniformly between its low and high value and records how often each gmina
stays in the top of the ranking.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from biogas_siting import potential as pot

SITING_KEYS = {"radius_km", "dso_max_km", "dso_min_mw", "gas_max_km"}
TOTALS = ["ch4_cattle", "ch4_pigs", "ch4_poultry", "ch4_manure", "ch4_bedding", "ch4_manure_bedded", "ch4_straw",
          "ch4_total"]


def one_at_a_time(gminas: pd.DataFrame, base: dict) -> pd.DataFrame:
    a = pot.assumptions()
    ref = pot.potential(gminas, base)[TOTALS].sum()
    rows = []
    for _, r in a.iterrows():
        if r["key"] in SITING_KEYS or r["group"] in ("plants", "energy") or r["low"] == r["high"]:
            continue
        for side in ("low", "high"):
            tot = pot.potential(gminas, {**base, r["key"]: float(r[side])})[TOTALS].sum()
            rows.append({"key": r["key"], "side": side, "value": float(r[side]),
                         **{f"{c}_pct": 100.0 * (tot[c] / ref[c] - 1.0) if ref[c] else 0.0 for c in TOTALS}})
    return pd.DataFrame(rows)


def draw(rng: np.random.Generator, base: dict) -> dict:
    a = pot.assumptions()
    p = dict(base)
    for _, r in a.iterrows():
        if r["key"] in SITING_KEYS or r["low"] == r["high"]:
            continue
        p[r["key"]] = float(rng.uniform(r["low"], r["high"]))
    return p


def monte_carlo(gminas: pd.DataFrame, base: dict, n: int = 500, top: int = 50, seed: int = 0) -> tuple[pd.DataFrame, dict]:
    """Rank stability of the gminas' own potential when all coefficients are drawn at once."""
    rng = np.random.default_rng(seed)
    ref = pot.potential(gminas, base)["ch4_total"]
    ref_rank = ref.rank(ascending=False)
    in_top = np.zeros(len(gminas))
    ranks, totals, rhos = [], [], []
    for _ in range(n):
        p = draw(rng, base)
        out = pot.potential(gminas, p)
        rk = out["ch4_total"].rank(ascending=False)
        in_top += (rk <= top).to_numpy()
        ranks.append(rk.to_numpy())
        totals.append({c: float(out[c].sum()) for c in TOTALS})
        rhos.append(spearmanr(ref.to_numpy(), out["ch4_total"].to_numpy()).statistic)
    ranks = np.array(ranks)
    res = pd.DataFrame({"base_rank": ref_rank.to_numpy(), "p_top": in_top / n,
                        "rank_p05": np.percentile(ranks, 5, axis=0), "rank_p50": np.percentile(ranks, 50, axis=0),
                        "rank_p95": np.percentile(ranks, 95, axis=0)}, index=gminas.index)
    tot = pd.DataFrame(totals)
    summary = {"n": n, "top": top, "spearman_median": float(np.median(rhos)), "spearman_p05": float(np.percentile(rhos, 5)),
               "totals_p05": tot.quantile(0.05).to_dict(), "totals_p50": tot.quantile(0.5).to_dict(),
               "totals_p95": tot.quantile(0.95).to_dict(),
               "base_top_kept_median": float(np.median([(r[ref_rank.to_numpy() <= top] <= top).mean() for r in ranks]))}
    return res, summary


def site_overlap(a: pd.Series, b: pd.Series, top: int) -> float:
    """Share of the ``top`` sites of ranking ``a`` that are also in the top of ``b`` (same index)."""
    ta = set(a.sort_values(ascending=False).index[:top])
    tb = set(b.sort_values(ascending=False).index[:top])
    return len(ta & tb) / top
