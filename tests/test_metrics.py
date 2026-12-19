import numpy as np
import pandas as pd

from leftopen.evaluation.metrics import at_k_per_day, at_threshold, best_threshold, total_cost


def test_best_threshold_matches_brute_force():
    rng = np.random.default_rng(0)
    y = rng.integers(0, 2, 300)
    p = np.clip(y * 0.3 + rng.random(300) * 0.7, 0, 1)
    t, cost = best_threshold(y, p, c_fn=5, c_fp=1)
    brute = min(total_cost(y, p, c, 5, 1) for c in np.r_[np.unique(p), 2.0])
    assert cost == brute
    assert total_cost(y, p, t, 5, 1) == cost


def test_high_fn_cost_flags_everything():
    y = np.array([0, 1, 0, 1])
    p = np.array([0.1, 0.2, 0.3, 0.4])
    t, _ = best_threshold(y, p, c_fn=100, c_fp=1)
    assert at_threshold(y, p, t)["recall"] == 1.0


def test_at_k_per_day():
    created = pd.to_datetime(["2024-01-01"] * 10 + ["2024-01-02"] * 10)
    y = np.array([1] + [0] * 9 + [0] + [1] * 9)
    p = np.array([0.9] + [0.1] * 9 + [0.9] + [0.5] * 9)
    out = at_k_per_day(pd.Series(created), y, p, frac=0.1)
    assert out["reviewed_per_day"] == 1
    assert out["precision_at_k"] == 0.5  # day 1 hit, day 2 miss
    assert out["recall_at_k"] == 0.1  # 1 of 10 positives reviewed
