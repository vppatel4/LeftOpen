"""Loads the trained model and saved reports once, and answers prediction questions."""

import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path

import joblib
import pandas as pd

from leftopen import config
from leftopen.evaluation import metrics as M
from leftopen.features.serving import question_row
from leftopen.models.explain import top_reasons


@dataclass
class Paths:
    models: Path = Path(os.getenv("LEFTOPEN_MODELS_DIR", config.MODELS_DIR))
    reports: Path = Path(os.getenv("LEFTOPEN_REPORTS_DIR", config.REPORTS_DIR))
    processed: Path = Path(os.getenv("LEFTOPEN_PROCESSED_DIR", config.PROCESSED_DIR))


class ModelService:
    def __init__(self, paths: Paths | None = None):
        paths = paths or Paths()
        self.report = json.loads((paths.reports / "metrics.json").read_text())
        self.serving = json.loads((paths.models / "serving.json").read_text())
        self.version = self.report["model"]
        self.model = joblib.load(paths.models / f"{self.version}.joblib")
        self.threshold = float(self.report["threshold"])
        self.high_cutoff = float(self.report["high_cutoff"])
        test = pd.read_parquet(paths.processed / "test_preds.parquet")
        self.test_y = test["y"].to_numpy()
        self.test_p = test["score"].to_numpy()
        self.test_days = pd.to_datetime(test["created"]).dt.date.nunique()
        val = pd.read_parquet(paths.processed / "val_preds.parquet")
        self.val_y = val["y"].to_numpy()
        self.val_p = val[self.version].to_numpy()

    def risk_level(self, score: float) -> str:
        if score >= self.high_cutoff:
            return "high"
        if score >= self.threshold:
            return "medium"
        return "low"

    def predict(self, title, body, tags, posted_at=None, asker=None) -> dict:
        asker = asker or {}
        X = question_row(title, body, tags, self.serving, posted_at, **asker)
        score = float(self.model.predict_proba(X)[0, 1])
        return {
            "risk": score,
            "risk_level": self.risk_level(score),
            "flagged": score >= self.threshold,
            "threshold": self.threshold,
            "reasons": top_reasons(self.model, X, k=5)[0],
            "model_version": self.version,
        }

    def simulate(self, threshold=None, cost_fn=None, cost_fp=None) -> dict:
        c_fn = config.COST_FN if cost_fn is None else cost_fn
        c_fp = config.COST_FP if cost_fp is None else cost_fp
        if threshold is None:
            # new costs -> pick the cheapest threshold on validation, like training did
            threshold, _ = M.best_threshold(self.val_y, self.val_p, c_fn, c_fp)
        r = M.at_threshold(self.test_y, self.test_p, threshold)
        flagged = r["confusion"]["tp"] + r["confusion"]["fp"]
        return {
            "threshold": float(threshold),
            "precision": r["precision"],
            "recall": r["recall"],
            "f1": r["f1"],
            "flagged_per_day": flagged / self.test_days,
            "total_cost": M.total_cost(self.test_y, self.test_p, threshold, c_fn, c_fp),
            "cost_fn": c_fn,
            "cost_fp": c_fp,
            "confusion": r["confusion"],
        }


def input_hash(title: str, body: str, tags: list[str]) -> str:
    raw = json.dumps([title, body, sorted(tags)], ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()
