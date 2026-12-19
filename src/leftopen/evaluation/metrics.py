"""Metrics, cost based threshold and precision/recall@K."""

import numpy as np
import pandas as pd
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)

from leftopen import config


def total_cost(y, p, threshold, c_fn=config.COST_FN, c_fp=config.COST_FP) -> float:
    flagged = p >= threshold
    fn = np.sum((y == 1) & ~flagged)
    fp = np.sum((y == 0) & flagged)
    return float(c_fn * fn + c_fp * fp)


def best_threshold(y, p, c_fn=config.COST_FN, c_fp=config.COST_FP) -> tuple[float, float]:
    """Try every distinct score as a threshold (plus 'flag nothing') and keep the cheapest."""
    y = np.asarray(y)
    p = np.asarray(p)
    order = np.argsort(-p)
    p_sorted, y_sorted = p[order], y[order]
    # flagging the top i questions: FP = negatives among them, FN = positives not among them
    tp = np.concatenate([[0], np.cumsum(y_sorted)])
    fp = np.concatenate([[0], np.cumsum(1 - y_sorted)])
    fn = y.sum() - tp
    cost = c_fn * fn + c_fp * fp
    # only cut between different scores, so ties are flagged together
    valid = np.concatenate([[True], np.r_[p_sorted[1:] != p_sorted[:-1], True]])
    cost = np.where(valid, cost, np.inf)
    i = int(np.argmin(cost))
    threshold = 1.0 + 1e-9 if i == 0 else float(p_sorted[i - 1])
    return threshold, float(cost[i])


def at_threshold(y, p, threshold) -> dict:
    pred = (np.asarray(p) >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    return {
        "threshold": float(threshold),
        "precision": float(precision_score(y, pred, zero_division=0)),
        "recall": float(recall_score(y, pred, zero_division=0)),
        "f1": float(f1_score(y, pred, zero_division=0)),
        "confusion": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
    }


def ranking(y, p) -> dict:
    return {
        "pr_auc": float(average_precision_score(y, p)),
        "roc_auc": float(roc_auc_score(y, p)),
    }


def at_k_per_day(created: pd.Series, y, p, frac=config.REVIEW_FRAC) -> dict:
    """Each day, helpers review the top `frac` of that day's questions by risk.

    precision@K = share of reviewed questions that really went unanswered.
    recall@K    = share of all unanswered questions that got reviewed.
    """
    df = pd.DataFrame({"day": pd.to_datetime(created).dt.date, "y": y, "p": p})
    df["rank"] = df.groupby("day")["p"].rank(ascending=False, method="first")
    df["k"] = np.ceil(df.groupby("day")["p"].transform("size") * frac)
    reviewed = df["rank"] <= df["k"]
    return {
        "review_frac": frac,
        "reviewed_per_day": float(reviewed.groupby(df["day"]).sum().mean()),
        "precision_at_k": float(df.loc[reviewed, "y"].mean()),
        "recall_at_k": float(df.loc[reviewed, "y"].sum() / max(df["y"].sum(), 1)),
    }
