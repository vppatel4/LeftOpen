"""Drift and cost checks, computed from the SAVED validation/test predictions.

This does not re-score anything; it only reads what `evaluate` already wrote.

Usage:
    python -m leftopen.evaluation.drift
"""

import json

import pandas as pd
from sklearn.metrics import average_precision_score

from leftopen import config
from leftopen.evaluation.metrics import total_cost


def main() -> None:
    report_path = config.REPORTS_DIR / "metrics.json"
    report = json.loads(report_path.read_text())
    thr = report["threshold"]
    val = pd.read_parquet(config.PROCESSED_DIR / "val_preds.parquet")
    test = pd.read_parquet(config.PROCESSED_DIR / "test_preds.parquet")
    splits = {
        "validation": (val["y"].to_numpy(), val[report["model"]].to_numpy()),
        "test": (test["y"].to_numpy(), test["score"].to_numpy()),
    }

    costs = {}
    for name, (y, p) in splits.items():
        costs[name] = {
            "model": total_cost(y, p, thr),
            "flag_all": total_cost(y, p, -1.0),
            "flag_none": total_cost(y, p, 2.0),
            "share_flagged": float((p >= thr).mean()),
            "mean_predicted": float(p.mean()),
            "actual_rate": float(y.mean()),
        }

    test["year"] = pd.to_datetime(test["created"]).dt.year
    by_year = []
    for year, d in test.groupby("year"):
        ap = average_precision_score(d["y"], d["score"])
        by_year.append({
            "year": int(year), "questions": len(d), "actual_rate": float(d["y"].mean()),
            "mean_predicted": float(d["score"].mean()), "pr_auc": float(ap),
            "pr_auc_lift": float(ap / d["y"].mean()),
        })

    report["costs"] = costs
    report["test_by_year"] = by_year
    report_path.write_text(json.dumps(report, indent=2))

    lines = [
        "# Drift and cost check",
        "",
        "Computed by `python -m leftopen.evaluation.drift` from the saved predictions of the "
        f"final model (`{report['model']}`) at threshold {thr:.3f} "
        f"(C_fn={report['cost_fn']:g}, C_fp={report['cost_fp']:g}).",
        "",
        "## Cost of three simple policies",
        "",
        "| Split | Model at threshold | Flag everything | Flag nothing | Share flagged by model |",
        "|---|---|---|---|---|",
    ]
    for name, c in costs.items():
        lines.append(f"| {name} | {c['model']:,.0f} | {c['flag_all']:,.0f} | "
                     f"{c['flag_none']:,.0f} | {c['share_flagged']:.0%} |")
    lines += [
        "",
        "## Calibration under drift",
        "",
        "| Split | Mean predicted risk | Actual unanswered rate |",
        "|---|---|---|",
    ]
    for name, c in costs.items():
        lines.append(f"| {name} | {c['mean_predicted']:.1%} | {c['actual_rate']:.1%} |")
    lines += [
        "",
        "## Test set by year",
        "",
        "| Year | Questions | Actual rate | Mean predicted | PR-AUC | PR-AUC / base rate |",
        "|---|---|---|---|---|---|",
    ]
    for r in by_year:
        lines.append(f"| {r['year']} | {r['questions']:,} | {r['actual_rate']:.1%} | "
                     f"{r['mean_predicted']:.1%} | {r['pr_auc']:.3f} | {r['pr_auc_lift']:.2f} |")
    (config.REPORTS_DIR / "drift.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
