import numpy as np
import pytest

from biogas_siting import validate


def test_auc_extremes_and_ties():
    y = np.array([0, 0, 1, 1])
    assert validate.auc(y, np.array([1, 2, 3, 4])) == 1.0
    assert validate.auc(y, np.array([4, 3, 2, 1])) == 0.0
    assert validate.auc(y, np.array([1, 1, 1, 1])) == 0.5


def test_auc_matches_pairwise_definition():
    rng = np.random.default_rng(3)
    y = rng.random(200) < 0.2
    s = rng.normal(size=200) + y
    pairs = [(a > b) + 0.5 * (a == b) for a in s[y] for b in s[~y]]
    assert validate.auc(y, s) == pytest.approx(np.mean(pairs))
    a, lo, hi = validate.auc_ci(y, s, n_boot=200)
    assert lo <= a <= hi


def test_logistic_recovers_direction_and_cv_runs():
    rng = np.random.default_rng(0)
    X = rng.normal(size=(3000, 2))
    y = (rng.random(3000) < 1 / (1 + np.exp(-(-2 + 1.5 * X[:, 0])))).astype(float)
    w = validate.logistic_fit(X, y, l2=0.1)
    assert w[1] > 1.0 and abs(w[2]) < 0.3
    folds = validate.folds_from_groups(np.arange(3000) % 50, k=5)
    pooled, per = validate.cross_validated_auc(X, y.astype(bool), folds)
    assert 0.75 < pooled < 0.95 and len(per) == 5


def test_blocks_keep_neighbours_together():
    x = np.array([0, 10, 150_000, 150_010.0])
    y = np.zeros(4)
    ids = validate.block_ids(x, y, 100_000)
    assert ids[0] == ids[1] and ids[2] == ids[3] and ids[0] != ids[2]
    f = validate.folds_from_groups(ids, k=2, seed=1)
    assert f[0] == f[1] and f[2] == f[3]


def test_top_share():
    y = np.array([1, 0, 0, 0, 1, 0, 0, 0, 0, 0], bool)
    s = np.arange(10.0)[::-1]                     # first item scores highest
    assert validate.top_share(y, s, 0.1) == 0.5


def test_block_bootstrap_is_wider_for_clustered_sites():
    # 40 blocks of 50 sites; whether a block holds plants and has a high score is decided per block
    rng = np.random.default_rng(5)
    blocks = np.repeat(np.arange(40), 50)
    level = rng.normal(size=40)[blocks]
    s = level + 0.1 * rng.normal(size=2000)
    y = rng.random(2000) < 1 / (1 + np.exp(-(-3 + 1.5 * level)))
    a, lo, hi = validate.auc_ci(y, s, n_boot=300)
    a2, lo2, hi2 = validate.auc_ci(y, s, n_boot=300, groups=blocks)
    assert a == a2
    assert (hi2 - lo2) > 1.5 * (hi - lo)
