"""Two honest baselines. Every real model must beat these to be worth anything."""

import numpy as np
import pandas as pd

RARE_TAG_PAST_COUNT = 50  # a tag seen fewer than this many times before counts as "rare"


class MajorityBaseline:
    """Gives every question the same score: the share of unanswered questions in train.

    With one constant score it can't rank anything, so its PR-AUC equals the positive rate.
    """

    def fit(self, X: pd.DataFrame, y) -> "MajorityBaseline":
        self.rate_ = float(np.mean(y))
        return self

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        p = np.full(len(X), self.rate_)
        return np.column_stack([1 - p, p])


class RuleBaseline:
    """Simple rule from the EDA: a long body OR a rare tag -> risky (score 1), otherwise 0.

    "Long" = in the longest 20% of training bodies. (The EDA showed that "no code block" is
    NOT a risk signal on this site, so the rule uses the two signals that were.)
    """

    def fit(self, X: pd.DataFrame, y) -> "RuleBaseline":
        self.long_body_ = float(X["body_len"].quantile(0.8))
        return self

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        risky = (X["body_len"] >= self.long_body_) | (X["tag_count_min"] < RARE_TAG_PAST_COUNT)
        p = risky.astype(float).to_numpy()
        return np.column_stack([1 - p, p])
