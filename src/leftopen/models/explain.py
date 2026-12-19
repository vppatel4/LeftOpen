"""Top reasons behind one prediction.

- LightGBM: pred_contrib=True gives how much each feature pushed this score up or down
  (in log-odds). No SHAP library needed.
- Logistic regression: coefficient x feature value (also in log-odds).
"""

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.pipeline import Pipeline

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

NICE = {
    "title_len": "title length",
    "body_len": "body length",
    "n_code_blocks": "number of code blocks",
    "n_links": "number of links",
    "n_images": "number of images",
    "title_ends_q": "title ends with '?'",
    "n_tags": "number of tags",
    "tag_rate_mean": "past answer rate of its tags",
    "tag_rate_min": "past answer rate of its weakest tag",
    "tag_count_min": "how often its rarest tag was used before",
    "asker_prev_questions": "asker's earlier questions",
    "asker_prev_answers": "asker's earlier answers",
    "asker_account_age_days": "asker's account age",
}


def nice_name(raw: str) -> str:
    """'counts__body_len' -> 'body length', 'text__index scan' -> 'words: "index scan"'."""
    group, _, name = raw.partition("__")
    if group == "text":
        return f'words: "{name}"'
    if group == "tags":
        return f"tag: {name.removeprefix('tag_')}"
    if group == "time":
        col, _, val = name.rpartition("_")
        if col == "hour":
            return f"posted at hour {val} (UTC)"
        return f"posted on a {DAYS[int(val)]}"
    return NICE.get(name, name)


def contributions(model: Pipeline, X: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """Per-row, per-feature push on the log-odds, plus the feature names."""
    pre, clf = model.named_steps["pre"], model.named_steps["clf"]
    Z = pre.transform(X)
    names = pre.get_feature_names_out()
    if isinstance(clf, LGBMClassifier):
        contrib = clf.booster_.predict(Z.astype(np.float32), pred_contrib=True)
        return np.asarray(contrib)[:, :-1], names  # last column is the bias
    Z = Z.toarray() if hasattr(Z, "toarray") else np.asarray(Z)
    return Z * clf.coef_[0], names


def top_reasons(model: Pipeline, X: pd.DataFrame, k: int = 5) -> list[list[dict]]:
    contrib, names = contributions(model, X)
    out = []
    for row in contrib:
        idx = np.argsort(-np.abs(row))[:k]
        out.append([
            {
                "feature": nice_name(names[i]),
                "effect": float(row[i]),
                "direction": "raises risk" if row[i] > 0 else "lowers risk",
            }
            for i in idx if row[i] != 0
        ])
    return out
