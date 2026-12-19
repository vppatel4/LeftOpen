"""Train baselines, logistic regression and LightGBM. Only train and validation are used here.

Tuning uses TimeSeriesSplit inside the training rows: each fold trains on older questions
and scores newer ones, like the real use case.

Usage:
    python -m leftopen.models.train            # everything
    python -m leftopen.models.train --only lr  # just baselines + logistic regression
"""

import argparse
import json
import time

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import GridSearchCV, TimeSeriesSplit

from leftopen import config
from leftopen.evaluation.experiments import log_run
from leftopen.features.build import STRUCT_COLS, feature_columns
from leftopen.models import pipelines
from leftopen.models.baselines import MajorityBaseline, RuleBaseline

CV = TimeSeriesSplit(n_splits=3)


def load():
    df = pd.read_parquet(config.PROCESSED_DIR / "features.parquet")
    df = df.sort_values(["created", "id"], kind="stable").reset_index(drop=True)
    cols = feature_columns(df)
    tag_cols = [c for c in cols if c != "text" and c not in STRUCT_COLS]
    return df, cols, tag_cols


def val_scores(model, X_val, y_val) -> tuple[np.ndarray, dict]:
    p = model.predict_proba(X_val)[:, 1]
    return p, {
        "val_pr_auc": average_precision_score(y_val, p),
        "val_roc_auc": roc_auc_score(y_val, p),
    }


def tune(name, pipe, grid, X, y):
    """Grid search with time based CV on train, then refit the best on all of train."""
    t = time.time()
    search = GridSearchCV(pipe, grid, scoring="average_precision", cv=CV, n_jobs=1, refit=True)
    search.fit(X, y)
    print(f"  {name}: best {search.best_params_} cv PR-AUC {search.best_score_:.4f}")
    return search.best_estimator_, search.best_params_, search.best_score_, time.time() - t


def main(only: str | None = None) -> None:
    df, cols, tag_cols = load()
    train, val = df[df["split"] == "train"], df[df["split"] == "val"]
    X_tr, y_tr = train[cols], train["unanswered_24h"].to_numpy()
    X_val, y_val = val[cols], val["unanswered_24h"].to_numpy()
    print(f"train {len(train):,} rows ({y_tr.mean():.1%} unanswered), "
          f"val {len(val):,} rows ({y_val.mean():.1%} unanswered)")

    config.MODELS_DIR.mkdir(exist_ok=True)
    preds_path = config.PROCESSED_DIR / "val_preds.parquet"
    results_path = config.REPORTS_DIR / "val_results.json"
    if only == "lgbm":  # keep the earlier baseline + LR results, add LightGBM to them
        preds = pd.read_parquet(preds_path)
        results = json.loads(results_path.read_text())
    else:
        preds = pd.DataFrame({"id": val["id"].to_numpy(), "y": y_val})
        results = {}

    def record(name, model, params, cv_score, secs):
        p, m = val_scores(model, X_val, y_val)
        m["cv_pr_auc"] = cv_score
        preds[name] = p
        results[name] = {k: v for k, v in m.items() if v is not None} | {"params": params}
        log_run(name, params, m, secs)
        joblib.dump(model, config.MODELS_DIR / f"{name}.joblib")
        print(f"  {name}: val PR-AUC {m['val_pr_auc']:.4f}  ROC-AUC {m['val_roc_auc']:.4f}")

    if only != "lgbm":
        train_baselines_and_lr(record, tag_cols, X_tr, y_tr)

    if only != "lr":
        print("lightgbm ...")
        neg_pos = float((y_tr == 0).sum() / (y_tr == 1).sum())
        for spw, suffix in [(1.0, ""), (neg_pos, "_balanced")]:
            m, params, cv, secs = tune(
                "lgbm" + suffix, pipelines.lgbm(tag_cols, scale_pos_weight=spw),
                {"clf__num_leaves": [31, 63]}, X_tr, y_tr,
            )
            record("lgbm" + suffix, m, params | {"scale_pos_weight": round(spw, 3)}, cv, secs)

    preds.to_parquet(preds_path, index=False)
    results_path.write_text(json.dumps(results, indent=2))
    print("done")


def train_baselines_and_lr(record, tag_cols, X_tr, y_tr):
    print("baselines ...")
    for name, model in [("majority", MajorityBaseline()), ("rule", RuleBaseline())]:
        t = time.time()
        model.fit(X_tr, y_tr)
        record(name, model, {}, None, time.time() - t)

    print("logistic regression ...")
    for balanced in (False, True):
        suffix = "_balanced" if balanced else ""
        m, params, cv, secs = tune(
            "lr_struct" + suffix, pipelines.lr_structured(tag_cols, balanced),
            {"clf__C": [0.1, 1.0, 10.0]}, X_tr, y_tr,
        )
        record("lr_struct" + suffix, m, params, cv, secs)

        m, params, cv, secs = tune(
            "lr_text" + suffix, pipelines.lr_text(tag_cols, balanced),
            {"clf__C": [0.3, 1.0, 3.0]}, X_tr, y_tr,
        )
        record("lr_text" + suffix, m, params, cv, secs)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=["lr", "lgbm"], default=None)
    main(ap.parse_args().only)
