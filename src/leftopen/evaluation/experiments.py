"""Append one row per run to reports/experiments.csv (a tiny MLflow replacement)."""

import csv
import json
import subprocess
from datetime import datetime, timezone

from leftopen import config

FIELDS = ["time_utc", "git_commit", "model", "params", "cv_pr_auc", "val_pr_auc",
          "val_roc_auc", "fit_seconds"]


def git_commit() -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
            cwd=config.ROOT, check=True,
        )
        return out.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def log_run(model: str, params: dict, metrics: dict, fit_seconds: float) -> None:
    path = config.REPORTS_DIR / "experiments.csv"
    path.parent.mkdir(exist_ok=True)
    new = not path.exists()
    row = {
        "time_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
        "git_commit": git_commit(),
        "model": model,
        "params": json.dumps(params, sort_keys=True),
        "cv_pr_auc": _fmt(metrics.get("cv_pr_auc")),
        "val_pr_auc": _fmt(metrics.get("val_pr_auc")),
        "val_roc_auc": _fmt(metrics.get("val_roc_auc")),
        "fit_seconds": f"{fit_seconds:.1f}",
    }
    with open(path, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerow(row)


def _fmt(x) -> str:
    return "" if x is None else f"{x:.4f}"
