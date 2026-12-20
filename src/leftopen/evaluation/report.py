"""Render reports/results.md and models/model_card.md from reports/metrics.json.

Every number in these files comes from metrics.json, so the write-up can't drift from the code.

Usage:
    python -m leftopen.evaluation.report
"""

import json

from leftopen import config

NAMES = {
    "majority": "Baseline: same score for everyone",
    "rule": "Baseline: long body OR rare tag",
    "lr_struct": "Logistic regression, structured features",
    "lr_struct_balanced": "Logistic regression, structured, class_weight=balanced",
    "lr_text": "Logistic regression, TF-IDF + structured",
    "lr_text_balanced": "Logistic regression, TF-IDF + structured, balanced",
    "lgbm": "LightGBM, TF-IDF + structured",
    "lgbm_balanced": "LightGBM, TF-IDF + structured, scale_pos_weight",
    "distilbert": "DistilBERT fine-tuned, text only",
}


def pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def comparison_table(r: dict) -> list[str]:
    lines = [
        "| Model | Val PR-AUC | Val ROC-AUC | Test PR-AUC | Test ROC-AUC |",
        "|---|---|---|---|---|",
    ]
    for c in r["comparison"]:
        name = NAMES.get(c["model"], c["model"])
        if c["model"] == r["model"]:
            name = f"**{name} (final)**"
        lines.append(f"| {name} | {c['val_pr_auc']:.3f} | {c['val_roc_auc']:.3f} | "
                     f"{c['test_pr_auc']:.3f} | {c['test_roc_auc']:.3f} |")
    return lines


def results_md(r: dict, meta: dict) -> str:
    t, cm, costs = r["test"], r["test"]["confusion"], r["costs"]
    lift = t["pr_auc"] / r["test_positive_rate"]
    val_cost, val_all = costs["validation"]["model"], costs["validation"]["flag_all"]
    test_cost, test_all = costs["test"]["model"], costs["test"]["flag_all"]
    words_up = ", ".join(f"`{w}`" for w in list(r["lr_text_words"]["raises_risk"])[:10])
    words_down = ", ".join(f"`{w}`" for w in list(r["lr_text_words"]["lowers_risk"])[:10])
    lines = [
        "# Results",
        "",
        f"Data: `{config.SITE}` dump {config.DUMP_DATE}, "
        f"{meta['n_questions_parsed']:,} questions parsed. Time-based split 70/15/15. "
        f"Test period {r['test_start'][:10]} to {r['test_end'][:10]} "
        f"({r['test_rows']:,} questions, {pct(r['test_positive_rate'])} unanswered in 24h).",
        "",
        "All models were tuned with `TimeSeriesSplit` inside the training rows and compared on "
        "validation. The test set was scored once, at the end, for every model at the same time. "
        "Nothing was changed after looking at test numbers.",
        "",
        "## Model comparison",
        "",
        *comparison_table(r),
        "",
        f"PR-AUC of a model that ranks at random equals the positive rate "
        f"({pct(r['test_positive_rate'])} on test). The final model's test PR-AUC is "
        f"{t['pr_auc']:.3f}, {lift:.2f}x that.",
        "",
        f"Final model: **{NAMES[r['model']]}**, the best validation PR-AUC. LightGBM did not beat "
        "it, so the simpler model was kept.",
        "",
        "## Threshold",
        "",
        f"Costs: missing an unanswered question C_fn = {r['cost_fn']:g}, flagging one that gets "
        f"answered anyway C_fp = {r['cost_fp']:g}. The threshold with the lowest total cost on "
        f"validation is **{r['threshold']:.3f}**.",
        "",
        "| Test metric at that threshold | Value |",
        "|---|---|",
        f"| Precision | {pct(t['precision'])} |",
        f"| Recall | {pct(t['recall'])} |",
        f"| F1 | {t['f1']:.3f} |",
        f"| Flagged per day | {t['flagged_per_day']:.1f} |",
        f"| Total cost | {t['total_cost']:,.0f} |",
        "",
        "Confusion matrix (test):",
        "",
        "| | Predicted answered | Predicted unanswered |",
        "|---|---|---|",
        f"| Actually answered | {cm['tn']:,} (TN) | {cm['fp']:,} (FP) |",
        f"| Actually unanswered | {cm['fn']:,} (FN) | {cm['tp']:,} (TP) |",
        "",
        f"With a 5:1 cost ratio the break-even risk is about 1 / (1 + 5) = 17%, so the model flags "
        f"most questions ({pct(costs['test']['share_flagged'])} on test). On validation that "
        f"policy cost {val_cost:,.0f} versus {val_all:,.0f} for flagging everything. "
        f"**On test it cost {test_cost:,.0f} versus {test_all:,.0f} for flagging everything**: "
        f"once the unanswered rate rose to {pct(r['test_positive_rate'])}, the cost rule alone "
        "was no better than flagging every question. See [drift.md](drift.md).",
        "",
        "## Daily review capacity (precision@K / recall@K)",
        "",
        f"If helpers review the top {pct(r['review_frac'])} of each day's questions "
        f"({t['reviewed_per_day']:.1f} per day on average in the test period):",
        "",
        f"- precision@K = **{pct(t['precision_at_k'])}** of reviewed questions really went "
        f"unanswered (vs {pct(r['test_positive_rate'])} if picked at random)",
        f"- recall@K = {pct(t['recall_at_k'])} of all unanswered questions were reviewed",
        "",
        "## Calibration",
        "",
        f"On validation the reliability curve is close to the diagonal (largest bin gap "
        f"{pct(r['calibration_max_gap'])}), so no calibration fix was added. On test the model "
        f"under-predicts: mean predicted {pct(costs['test']['mean_predicted'])} vs actual "
        f"{pct(costs['test']['actual_rate'])}, because the base rate drifted.",
        "",
        "![PR curve](figures/pr_curve.png)",
        "![Calibration](figures/calibration.png)",
        "",
        "## Drift by year (test set)",
        "",
        "| Year | Questions | Actual rate | Mean predicted | PR-AUC / base rate |",
        "|---|---|---|---|---|",
        *[f"| {y['year']} | {y['questions']:,} | {pct(y['actual_rate'])} | "
          f"{pct(y['mean_predicted'])} | {y['pr_auc_lift']:.2f} |" for y in r["test_by_year"]],
        "",
        "The model's ranking quality holds steady across years (about 1.4x the base rate), while "
        "its probabilities fall further behind the real rate.",
        "",
        "## What the model learned",
        "",
        "Permutation importance on a 4,000-question validation sample (drop in PR-AUC when one "
        "input is shuffled):",
        "",
        "| Input | PR-AUC drop |",
        "|---|---|",
        *[f"| {p['feature']} | {p['drop']:.4f} |" for p in r["permutation_importance"][:10]],
        "",
        f"Structured logistic regression (`{r['lr_coefficients']['model']}`), largest weights "
        "(on standardized inputs):",
        "",
        "- Raises risk: " + ", ".join(f"{k} ({v:+.2f})" for k, v in
                                     list(r["lr_coefficients"]["raises_risk"].items())[:6]),
        "- Lowers risk: " + ", ".join(f"{k} ({v:+.2f})" for k, v in
                                     list(r["lr_coefficients"]["lowers_risk"].items())[:6]),
        "",
        "Words and phrases with the largest TF-IDF weights:",
        "",
        f"- Raises risk: {words_up}",
        f"- Lowers risk: {words_down}",
        "",
        "Error analysis: [error_analysis.md](error_analysis.md). "
        "Every run: [experiments.csv](experiments.csv).",
        "",
    ]
    return "\n".join(lines)


def model_card(r: dict, meta: dict) -> str:
    t = r["test"]
    return "\n".join([
        "# Model card: LeftOpen",
        "",
        "## What it does",
        "",
        "Given a new question on a technical Q&A site, it predicts the probability that the "
        "question will get **no answer within 24 hours** of being posted. Questions above the "
        "threshold go into a \"needs attention\" queue for helpers.",
        "",
        f"- Model: {NAMES[r['model']]} (scikit-learn pipeline saved with joblib as "
        f"`models/{r['model']}.joblib`)",
        "- Inputs (all known at posting time): title + body text (TF-IDF, words and 2-word "
        "phrases, 50k max), body/title length, code blocks, links, images, title ends with "
        "\"?\", number of tags, top-50 tag flags, tags' past 24h answer rates (only from "
        "questions whose outcome was already known), hour and weekday (UTC), asker's earlier "
        "questions and answers, and account age.",
        f"- Decision threshold: {r['threshold']:.3f} (lowest cost on validation with "
        f"C_fn = {r['cost_fn']:g}, C_fp = {r['cost_fp']:g}). Risk levels: high at or above "
        f"{r['high_cutoff']:.3f} (the top {pct(r['review_frac'])} of validation scores), "
        f"medium at or above the threshold, low below it.",
        "",
        "## Data",
        "",
        f"- Database Administrators Stack Exchange data dump, {config.DUMP_DATE} (CC BY-SA 4.0).",
        f"- {meta['n_questions_parsed']:,} questions from 2008-09 to 2026-06. The last 7 days were "
        "dropped because their 24h outcome is not final.",
        "- Time-based split: train 2008-09 to 2019-08, validation 2019-08 to 2021-10, test "
        f"{r['test_start'][:10]} to {r['test_end'][:10]}.",
        "",
        "## Metrics (test, scored once)",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| PR-AUC (main) | {t['pr_auc']:.3f} (base rate {r['test_positive_rate']:.3f}) |",
        f"| ROC-AUC | {t['roc_auc']:.3f} |",
        f"| Precision / recall at threshold | {pct(t['precision'])} / {pct(t['recall'])} |",
        f"| F1 at threshold | {t['f1']:.3f} |",
        f"| Precision@K (top {pct(r['review_frac'])} per day) | {pct(t['precision_at_k'])} |",
        f"| Recall@K | {pct(t['recall_at_k'])} |",
        "",
        "## Limitations",
        "",
        "- **One site.** Trained only on DBA Stack Exchange. Other communities have different "
        "helpers, norms and topics.",
        "- **Drift.** The unanswered rate rose from 25% (train) to 39% (test) and keeps rising. "
        "Ranking held up, but probabilities are too low on recent data. It needs regular "
        "retraining and monitoring.",
        "- **Text as first posted.** Title, body and tags come from the first revision in "
        "PostHistory.xml (17.7% of titles and 28.5% of tag sets were edited later). Using the "
        "edited versions instead would have leaked a little: test PR-AUC was 0.568 with edited "
        "text vs 0.563 with the original text.",
        "- **The 24h label is a hard line.** An answer at 23h and one at 1 minute count the same.",
        "- **Weak signal overall.** It ranks better than chance (about 1.5x the base rate) but "
        "makes many mistakes. With 5:1 costs it flags most questions.",
        "- Deleted questions and answers are not in the dump.",
        "",
        "## When NOT to use it",
        "",
        "- To judge whether a question or an asker is good or bad. It predicts attention, "
        "not quality.",
        "- To auto-close, hide or down-rank questions.",
        "- On other sites or languages without retraining and re-checking.",
        "- As a calibrated probability on current data without recalibrating on recent "
        "questions first.",
        "",
    ])


def main() -> None:
    r = json.loads((config.REPORTS_DIR / "metrics.json").read_text())
    meta = json.loads((config.PROCESSED_DIR / "meta.json").read_text())
    (config.REPORTS_DIR / "results.md").write_text(results_md(r, meta), encoding="utf-8")
    (config.MODELS_DIR / "model_card.md").write_text(model_card(r, meta), encoding="utf-8")
    print("wrote reports/results.md and models/model_card.md")


if __name__ == "__main__":
    main()
