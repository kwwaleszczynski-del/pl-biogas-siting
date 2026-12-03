"""Do the existing plants sit where the model sees potential?

Every land hexagon is a candidate site; those holding at least one registered installation are the
positives. The score is the gross catchment potential (before the plants are subtracted, otherwise the
test would be circular). The area under the ROC curve says how well the score orders plant hexagons above
the rest. A logistic model on the substrate components is then cross-validated with random folds and with
spatial blocks: when random folds score much better, the model is learning neighbourhoods, not substrates.
"""

from __future__ import annotations

import numpy as np
from scipy.stats import rankdata


def auc(y: np.ndarray, s: np.ndarray) -> float:
    """Area under the ROC curve via the Mann-Whitney statistic (ties count one half)."""
    y = np.asarray(y, bool)
    s = np.asarray(s, float)
    n1, n0 = y.sum(), (~y).sum()
    if n1 == 0 or n0 == 0:
        return float("nan")
    r = rankdata(s)
    return float((r[y].sum() - n1 * (n1 + 1) / 2.0) / (n1 * n0))


def auc_ci(y: np.ndarray, s: np.ndarray, n_boot: int = 500, seed: int = 0,
           groups: np.ndarray | None = None) -> tuple[float, float, float]:
    """AUC with a bootstrap 90 % interval.

    Without ``groups``, positives and negatives are resampled separately, as if every site were independent.
    With ``groups`` (spatial blocks), whole blocks are resampled with replacement: neighbouring sites share most
    of their catchment, so they are not independent and the per-site interval would be too narrow."""
    rng = np.random.default_rng(seed)
    y = np.asarray(y, bool)
    s = np.asarray(s, float)
    vals = []
    if groups is None:
        pos, neg = np.flatnonzero(y), np.flatnonzero(~y)
        for _ in range(n_boot):
            i = np.concatenate([rng.choice(pos, len(pos)), rng.choice(neg, len(neg))])
            vals.append(auc(y[i], s[i]))
    else:
        _, g = np.unique(np.asarray(groups), return_inverse=True)
        members = np.split(np.argsort(g, kind="stable"), np.cumsum(np.bincount(g))[:-1])
        for _ in range(n_boot):
            i = np.concatenate([members[k] for k in rng.integers(0, len(members), len(members))])
            vals.append(auc(y[i], s[i]))
    lo, hi = np.nanpercentile(vals, [5, 95])
    return auc(y, s), float(lo), float(hi)


def logistic_fit(X: np.ndarray, y: np.ndarray, l2: float = 1.0, iters: int = 50) -> np.ndarray:
    """Ridge-penalised logistic regression by Newton steps; returns coefficients with the intercept first."""
    Xb = np.column_stack([np.ones(len(X)), X])
    w = np.zeros(Xb.shape[1])
    pen = np.full(Xb.shape[1], l2)
    pen[0] = 0.0
    for _ in range(iters):
        z = np.clip(Xb @ w, -30, 30)
        p = 1.0 / (1.0 + np.exp(-z))
        g = Xb.T @ (p - y) + pen * w
        H = (Xb * (p * (1 - p))[:, None]).T @ Xb + np.diag(pen)
        step = np.linalg.solve(H, g)
        w -= step
        if np.abs(step).max() < 1e-8:
            break
    return w


def logistic_predict(w: np.ndarray, X: np.ndarray) -> np.ndarray:
    return np.column_stack([np.ones(len(X)), X]) @ w


def block_ids(x: np.ndarray, y: np.ndarray, size: float) -> np.ndarray:
    """Square blocks of ``size`` metres, numbered."""
    bx = np.floor(x / size).astype(int)
    by = np.floor(y / size).astype(int)
    _, ids = np.unique(np.column_stack([bx, by]), axis=0, return_inverse=True)
    return ids.ravel()


def folds_from_groups(groups: np.ndarray, k: int, seed: int = 0) -> np.ndarray:
    """Assign whole groups to k folds at random."""
    rng = np.random.default_rng(seed)
    uniq = np.unique(groups)
    perm = rng.permutation(len(uniq))
    fold_of = {g: i % k for g, i in zip(uniq, perm, strict=True)}
    return np.array([fold_of[g] for g in groups])


def cross_validated_auc(X: np.ndarray, y: np.ndarray, folds: np.ndarray) -> tuple[float, list[float]]:
    """Pooled out-of-fold AUC and the AUC of each fold (folds without a positive are skipped)."""
    Xs = (X - X.mean(0)) / np.where(X.std(0) > 0, X.std(0), 1.0)
    pred = np.full(len(y), np.nan)
    per = []
    for f in np.unique(folds):
        test = folds == f
        if y[~test].sum() == 0:
            continue
        w = logistic_fit(Xs[~test], y[~test].astype(float))
        pred[test] = logistic_predict(w, Xs[test])
        if 0 < y[test].sum() < test.sum():
            per.append(auc(y[test], pred[test]))
    ok = np.isfinite(pred)
    return auc(y[ok], pred[ok]), per


def top_share(y: np.ndarray, s: np.ndarray, q: float) -> float:
    """Share of all positives that fall in the top ``q`` fraction of sites by score (lift = share / q)."""
    cut = np.quantile(s, 1 - q)
    y = np.asarray(y, bool)
    return float(y[s >= cut].sum() / max(1, y.sum()))
