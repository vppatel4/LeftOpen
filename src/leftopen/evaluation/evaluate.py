"""Pick the final model and threshold on validation, then touch the test set ONCE.

Usage:
    python -m leftopen.evaluation.evaluate                # final = best validation PR-AUC
    python -m leftopen.evaluation.evaluate --model lr_text  # force a choice
"""

import argparse
import json

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.calibration import calibration_curve  # noqa: E402
from sklearn.inspection import permutation_importance  # noqa: E402
from sklearn.metrics import precision_recall_curve  # noqa: E402

from leftopen import config  # noqa: E402
from leftopen.evaluation import metrics as M  # noqa: E402
from leftopen.models.explain import nice_name  # noqa: E402
from leftopen.models.train import load  # noqa: E402

BASELINES = {"majority", "rule"}
COCOA, TERRACOTTA, PLUM, MUSTARD, TAUPE = "#2D2220", "#C0573E", "#6B3E5C", "#D9A033", "#A38F80"


def style(ax):
    ax.set_facecolor("#FBF5EE")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.tick_params(colors=COCOA)
    ax.xaxis.label.set_color(COCOA)
    ax.yaxis.label.set_color(COCOA)
    ax.title.set_color(COCOA)


def downsample_curve(x, y, n=200):
    idx = np.unique(np.linspace(0, len(x) - 1, n).astype(int))
    return [{"recall": float(x[i]), "precision": float(y[i])} for i in idx]


def main(forced: str | None = None) -> None:
    df, cols, _ = load()
    val, test = df[df["split"] == "val"], df[df["split"] == "test"]
    y_val, y_test = val["unanswered_24h"].to_numpy(), test["unanswered_24h"].to_numpy()
    val_results = json.loads((config.REPORTS_DIR / "val_results.json").read_text())
    val_preds = pd.read_parquet(config.PROCESSED_DIR / "val_preds.parquet")

    # 1. choose the final model on validation PR-AUC
    candidates = {k: v for k, v in val_results.items() if k not in BASELINES}
    best = max(candidates, key=lambda k: candidates[k]["val_pr_auc"])
    best_lr = max((k for k in candidates if k.startswith("lr")),
                  key=lambda k: candidates[k]["val_pr_auc"])
    gap = candidates[best]["val_pr_auc"] - candidates[best_lr]["val_pr_auc"]
    final = forced or best
    print(f"best on validation: {best}; best LR: {best_lr} (gap {gap:.4f}); final: {final}")
    model = joblib.load(config.MODELS_DIR / f"{final}.joblib")

    # 2. threshold with the lowest cost on validation
    p_val = val_preds[final].to_numpy()
    threshold, val_cost = M.best_threshold(y_val, p_val)
    print(f"threshold {threshold:.4f} (validation cost {val_cost:.0f})")

    # 3. calibration on validation
    frac_pos, mean_pred = calibration_curve(y_val, p_val, n_bins=10, strategy="quantile")
    calib = [{"predicted": float(a), "actual": float(b)}
             for a, b in zip(mean_pred, frac_pos, strict=True)]
    calib_gap = float(np.max(np.abs(frac_pos - mean_pred)))

    # 4. permutation importance on a validation sample (shuffle one column, see PR-AUC drop)
    sample = val.sample(min(4000, len(val)), random_state=config.RANDOM_STATE)
    perm = permutation_importance(
        model, sample[cols], sample["unanswered_24h"], scoring="average_precision",
        n_repeats=3, random_state=config.RANDOM_STATE, n_jobs=1,
    )
    importance = (
        pd.DataFrame({"feature": cols, "drop": perm.importances_mean, "std": perm.importances_std})
        .sort_values("drop", ascending=False)
    )

    # 5. logistic regression coefficients (structured model, easiest to read)
    lr_name = max((k for k in candidates if k.startswith("lr_struct")),
                  key=lambda k: candidates[k]["val_pr_auc"])
    lr = joblib.load(config.MODELS_DIR / f"{lr_name}.joblib")
    coef = pd.Series(lr.named_steps["clf"].coef_[0],
                     index=[nice_name(n) for n in lr.named_steps["pre"].get_feature_names_out()])
    coef = coef.sort_values()

    lrt_name = max((k for k in candidates if k.startswith("lr_text")),
                   key=lambda k: candidates[k]["val_pr_auc"])
    lrt = joblib.load(config.MODELS_DIR / f"{lrt_name}.joblib")
    names = lrt.named_steps["pre"].get_feature_names_out()
    text_coef = pd.Series(lrt.named_steps["clf"].coef_[0], index=names)
    text_coef = text_coef[text_coef.index.str.startswith("text__")]
    text_coef.index = text_coef.index.str.removeprefix("text__")
    text_coef = text_coef.sort_values()

    # 6. THE ONE TEST EVALUATION: every model scored once, nothing is changed afterwards
    print("scoring the test set (once) ...")
    comparison = []
    test_scores = {}
    for name in val_results:
        m = joblib.load(config.MODELS_DIR / f"{name}.joblib")
        p = m.predict_proba(test[cols])[:, 1]
        test_scores[name] = p
        r = M.ranking(y_test, p)
        comparison.append({
            "model": name,
            "val_pr_auc": val_results[name]["val_pr_auc"],
            "val_roc_auc": val_results[name]["val_roc_auc"],
            "test_pr_auc": r["pr_auc"],
            "test_roc_auc": r["roc_auc"],
        })
    p_test = test_scores[final]
    test_rank = M.ranking(y_test, p_test)
    test_thr = M.at_threshold(y_test, p_test, threshold)
    test_cost = M.total_cost(y_test, p_test, threshold)
    test_k = M.at_k_per_day(test["created"], y_test, p_test)
    days = test["created"].dt.date.nunique()
    flagged_per_day = (test_thr["confusion"]["tp"] + test_thr["confusion"]["fp"]) / days

    prec, rec, _ = precision_recall_curve(y_test, p_test)

    # figures
    config.FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(6, 4.5), facecolor="#F3E9DD")
    style(ax)
    ax.plot(rec, prec, color=TERRACOTTA, lw=2, label=f"{final} (PR-AUC {test_rank['pr_auc']:.3f})")
    ax.axhline(y_test.mean(), color=TAUPE, ls="--", lw=1, label="random / majority")
    ax.scatter([test_thr["recall"]], [test_thr["precision"]], s=90, color=PLUM, zorder=3,
               label=f"chosen threshold {threshold:.2f}")
    ax.set_xlabel("Recall")
    ax.set_ylabel("Precision")
    ax.set_title("Precision-recall curve on the test set")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(config.FIGURES_DIR / "pr_curve.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(5, 5), facecolor="#F3E9DD")
    style(ax)
    ax.plot([0, 1], [0, 1], color=TAUPE, ls="--", lw=1, label="perfectly calibrated")
    ax.plot(mean_pred, frac_pos, marker="o", color=TERRACOTTA, lw=2, label=final)
    ax.set_xlabel("Predicted risk")
    ax.set_ylabel("Actual share unanswered")
    ax.set_title("Reliability plot (validation)")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(config.FIGURES_DIR / "calibration.png", dpi=150)
    plt.close(fig)

    # saved outputs
    report = {
        "model": final,
        "best_on_validation": best,
        "best_lr": best_lr,
        "lr_gap": gap,
        "threshold": threshold,
        # "high" risk = score in the top REVIEW_FRAC of validation (fits the daily review list)
        "high_cutoff": float(np.quantile(p_val, 1 - config.REVIEW_FRAC)),
        "cost_fn": config.COST_FN,
        "cost_fp": config.COST_FP,
        "review_frac": config.REVIEW_FRAC,
        "test_rows": int(len(test)),
        "test_days": int(days),
        "test_positive_rate": float(y_test.mean()),
        "test_start": str(test["created"].min()),
        "test_end": str(test["created"].max()),
        "test": test_rank | test_thr | test_k | {
            "total_cost": test_cost, "flagged_per_day": flagged_per_day,
        },
        "validation_cost": val_cost,
        "comparison": comparison,
        "pr_curve": downsample_curve(rec, prec),
        "calibration": calib,
        "calibration_max_gap": calib_gap,
        "permutation_importance": importance.head(20).to_dict("records"),
        "lr_coefficients": {
            "model": lr_name,
            "raises_risk": coef.tail(10)[::-1].round(4).to_dict(),
            "lowers_risk": coef.head(10).round(4).to_dict(),
        },
        "lr_text_words": {
            "model": lrt_name,
            "raises_risk": text_coef.tail(15)[::-1].round(4).to_dict(),
            "lowers_risk": text_coef.head(15).round(4).to_dict(),
        },
    }
    (config.REPORTS_DIR / "metrics.json").write_text(json.dumps(report, indent=2))

    out = pd.DataFrame({
        "id": test["id"].to_numpy(), "created": test["created"].to_numpy(), "y": y_test,
        "score": p_test,
    })
    out.to_parquet(config.PROCESSED_DIR / "test_preds.parquet", index=False)
    write_error_examples(test, y_test, p_test, threshold)
    print(json.dumps(report["test"], indent=2))


def write_error_examples(test, y, p, threshold, n=20):
    df = test.assign(y=y, p=p)
    fp = df[(df["p"] >= threshold) & (df["y"] == 0)].sample(n, random_state=config.RANDOM_STATE)
    fn = df[(df["p"] < threshold) & (df["y"] == 1)].sample(n, random_state=config.RANDOM_STATE)
    q = pd.read_parquet(config.PROCESSED_DIR / "questions.parquet",
                        columns=["id", "hours_to_first_answer"])
    lines = ["# Error examples (test set, raw)", "",
             f"Random sample of {n} false positives and {n} false negatives at threshold "
             f"{threshold:.3f}. Generated by `python -m leftopen.evaluation.evaluate`.", ""]
    for title, part in [("False positives (flagged, but answered within 24h)", fp),
                        ("False negatives (not flagged, but stayed unanswered)", fn)]:
        part = part.merge(q, on="id", how="left")
        lines += [f"## {title}", ""]
        for _, r in part.iterrows():
            h = r["hours_to_first_answer"]
            outcome = "never answered" if pd.isna(h) else f"first answer after {h:.1f}h"
            text = r["text"][:350] + ("..." if len(r["text"]) > 350 else "")
            lines += [
                f"- **risk {r['p']:.2f}** · {outcome} · tags: {', '.join(r['tags'])} · "
                f"code blocks {r['n_code_blocks']} · asker earlier questions "
                f"{r['asker_prev_questions']} · rarest tag past count {int(r['tag_count_min'])}",
                f"  > {text}",
                "",
            ]
    (config.REPORTS_DIR / "error_examples.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=None)
    main(ap.parse_args().model)
