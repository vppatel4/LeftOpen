# Results

Data: `dba.stackexchange.com` dump 2026-06-30, 105,626 questions parsed. Time-based split 70/15/15. Test period 2021-10-24 to 2026-06-23 (15,843 questions, 38.7% unanswered in 24h).

All models were tuned with `TimeSeriesSplit` inside the training rows and compared on validation. The test set was scored once, at the end, for every model at the same time. Nothing was changed after looking at test numbers.

## Model comparison

| Model | Val PR-AUC | Val ROC-AUC | Test PR-AUC | Test ROC-AUC |
|---|---|---|---|---|
| Baseline: same score for everyone | 0.288 | 0.500 | 0.387 | 0.500 |
| Baseline: long body OR rare tag | 0.319 | 0.562 | 0.413 | 0.549 |
| Logistic regression, structured features | 0.443 | 0.661 | 0.532 | 0.646 |
| **Logistic regression, TF-IDF + structured (final)** | 0.469 | 0.687 | 0.563 | 0.673 |
| Logistic regression, structured, class_weight=balanced | 0.443 | 0.661 | 0.532 | 0.646 |
| Logistic regression, TF-IDF + structured, balanced | 0.468 | 0.687 | 0.562 | 0.673 |
| LightGBM, TF-IDF + structured | 0.455 | 0.680 | 0.546 | 0.666 |
| LightGBM, TF-IDF + structured, scale_pos_weight | 0.456 | 0.677 | 0.547 | 0.666 |

PR-AUC of a model that ranks at random equals the positive rate (38.7% on test). The final model's test PR-AUC is 0.563, 1.46x that.

Final model: **Logistic regression, TF-IDF + structured**, the best validation PR-AUC. LightGBM did not beat it, so the simpler model was kept.

## Threshold

Costs: missing an unanswered question C_fn = 5, flagging one that gets answered anyway C_fp = 1. The threshold with the lowest total cost on validation is **0.175**.

| Test metric at that threshold | Value |
|---|---|
| Precision | 42.5% |
| Recall | 91.9% |
| F1 | 0.581 |
| Flagged per day | 8.1 |
| Total cost | 10,110 |

Confusion matrix (test):

| | Predicted answered | Predicted unanswered |
|---|---|---|
| Actually answered | 2,103 (TN) | 7,615 (FP) |
| Actually unanswered | 499 (FN) | 5,626 (TP) |

With a 5:1 cost ratio the break-even risk is about 1 / (1 + 5) = 17%, so the model flags most questions (83.6% on test). On validation that policy cost 10,340 versus 11,277 for flagging everything. **On test it cost 10,110 versus 9,718 for flagging everything**: once the unanswered rate rose to 38.7%, the cost rule alone was no better than flagging every question. See [drift.md](drift.md).

## Daily review capacity (precision@K / recall@K)

If helpers review the top 10.0% of each day's questions (1.5 per day on average in the test period):

- precision@K = **59.5%** of reviewed questions really went unanswered (vs 38.7% if picked at random)
- recall@K = 23.4% of all unanswered questions were reviewed

## Calibration

On validation the reliability curve is close to the diagonal (largest bin gap 3.9%), so no calibration fix was added. On test the model under-predicts: mean predicted 33.8% vs actual 38.7%, because the base rate drifted.

![PR curve](figures/pr_curve.png)
![Calibration](figures/calibration.png)

## Drift by year (test set)

| Year | Questions | Actual rate | Mean predicted | PR-AUC / base rate |
|---|---|---|---|---|
| 2021 | 1,021 | 30.2% | 29.9% | 1.40 |
| 2022 | 5,389 | 35.8% | 31.1% | 1.42 |
| 2023 | 4,477 | 37.3% | 33.5% | 1.43 |
| 2024 | 3,097 | 42.5% | 36.2% | 1.43 |
| 2025 | 1,466 | 46.7% | 39.7% | 1.38 |
| 2026 | 393 | 55.5% | 44.6% | 1.41 |

The model's ranking quality holds steady across years (about 1.4x the base rate), while its probabilities fall further behind the real rate.

## What the model learned

Permutation importance on a 4,000-question validation sample (drop in PR-AUC when one input is shuffled):

| Input | PR-AUC drop |
|---|---|
| text | 0.0764 |
| tag_rate_mean | 0.0308 |
| body_len | 0.0275 |
| tag_postgresql | 0.0095 |
| tag_sql-server | 0.0061 |
| asker_prev_questions | 0.0033 |
| n_code_blocks | 0.0030 |
| title_ends_q | 0.0029 |
| day_of_week | 0.0027 |
| tag_count_min | 0.0024 |

Structured logistic regression (`lr_struct`), largest weights (on standardized inputs):

- Raises risk: body length (+0.35), tag: ssis (+0.26), tag: replication (+0.21), tag: locking (+0.15), tag: partitioning (+0.13), posted on a Saturday (+0.13)
- Lowers risk: tag: t-sql (-0.48), tag: select (-0.43), tag: join (-0.39), tag: sql-server (-0.38), past answer rate of its tags (-0.31), tag: availability-groups (-0.28)

Words and phrases with the largest TF-IDF weights:

- Raises risk: `rds`, `any`, `replication`, `issue`, `anyone`, `on`, `full text`, `azure`, `errors`, `in`
- Lowers risk: `select`, `column`, `the database`, `where`, `insert into`, `syntax`, `sql`, `question`, `clause`, `want`

Error analysis: [error_analysis.md](error_analysis.md). Every run: [experiments.csv](experiments.csv).
