# Results

Data: `dba.stackexchange.com` dump 2026-06-30, 105,626 questions parsed. Time-based split 70/15/15. Test period 2021-10-24 to 2026-06-23 (15,843 questions, 38.7% unanswered in 24h).

All models were tuned with `TimeSeriesSplit` inside the training rows and compared on validation. The test set was scored once, at the end, for every model at the same time. Nothing was changed after looking at test numbers.

## Model comparison

| Model | Val PR-AUC | Val ROC-AUC | Test PR-AUC | Test ROC-AUC |
|---|---|---|---|---|
| Baseline: same score for everyone | 0.288 | 0.500 | 0.387 | 0.500 |
| Baseline: long body OR rare tag | 0.323 | 0.567 | 0.418 | 0.556 |
| Logistic regression, structured features | 0.451 | 0.670 | 0.540 | 0.656 |
| **Logistic regression, TF-IDF + structured (final)** | 0.476 | 0.692 | 0.568 | 0.680 |
| Logistic regression, structured, class_weight=balanced | 0.451 | 0.670 | 0.540 | 0.656 |
| Logistic regression, TF-IDF + structured, balanced | 0.476 | 0.692 | 0.568 | 0.680 |
| LightGBM, TF-IDF + structured | 0.464 | 0.684 | 0.553 | 0.673 |
| LightGBM, TF-IDF + structured, scale_pos_weight | 0.462 | 0.683 | 0.551 | 0.671 |

PR-AUC of a model that ranks at random equals the positive rate (38.7% on test). The final model's test PR-AUC is 0.568, 1.47x that.

Final model: **Logistic regression, TF-IDF + structured**, the best validation PR-AUC. LightGBM did not beat it, so the simpler model was kept.

## Threshold

Costs: missing an unanswered question C_fn = 5, flagging one that gets answered anyway C_fp = 1. The threshold with the lowest total cost on validation is **0.180**.

| Test metric at that threshold | Value |
|---|---|
| Precision | 43.0% |
| Recall | 90.8% |
| F1 | 0.584 |
| Flagged per day | 7.9 |
| Total cost | 10,186 |

Confusion matrix (test):

| | Predicted answered | Predicted unanswered |
|---|---|---|
| Actually answered | 2,352 (TN) | 7,366 (FP) |
| Actually unanswered | 564 (FN) | 5,561 (TP) |

With a 5:1 cost ratio the break-even risk is about 1 / (1 + 5) = 17%, so the model flags most questions (81.6% on test). On validation that policy cost 10,250 versus 11,277 for flagging everything. **On test it cost 10,186 versus 9,718 for flagging everything**: once the unanswered rate rose to 38.7%, the cost rule alone was no better than flagging every question. See [drift.md](drift.md).

## Daily review capacity (precision@K / recall@K)

If helpers review the top 10.0% of each day's questions (1.5 per day on average in the test period):

- precision@K = **60.2%** of reviewed questions really went unanswered (vs 38.7% if picked at random)
- recall@K = 23.7% of all unanswered questions were in the reviewed set

## Calibration

On validation the reliability curve is close to the diagonal (largest bin gap 5.8%), so no calibration fix was added. On test the model under-predicts: mean predicted 34.1% vs actual 38.7%, because the base rate drifted.

![PR curve](figures/pr_curve.png)
![Calibration](figures/calibration.png)

## Drift by year (test set)

| Year | Questions | Actual rate | Mean predicted | PR-AUC / base rate |
|---|---|---|---|---|
| 2021 | 1,021 | 30.2% | 30.0% | 1.44 |
| 2022 | 5,389 | 35.8% | 31.4% | 1.43 |
| 2023 | 4,477 | 37.3% | 33.8% | 1.46 |
| 2024 | 3,097 | 42.5% | 36.3% | 1.43 |
| 2025 | 1,466 | 46.7% | 39.7% | 1.39 |
| 2026 | 393 | 55.5% | 45.0% | 1.44 |

The model's ranking quality holds steady across years (about 1.4x the base rate), while its probabilities fall further behind the real rate.

## What the model learned

Permutation importance on a 4,000-question validation sample (drop in PR-AUC when one input is shuffled):

| Input | PR-AUC drop |
|---|---|
| text | 0.0684 |
| body_len | 0.0381 |
| tag_rate_mean | 0.0307 |
| tag_sql-server | 0.0114 |
| tag_postgresql | 0.0110 |
| asker_prev_questions | 0.0043 |
| day_of_week | 0.0037 |
| n_code_blocks | 0.0035 |
| title_ends_q | 0.0028 |
| tag_count_min | 0.0023 |

Structured logistic regression (`lr_struct_balanced`), largest weights (on standardized inputs):

- Raises risk: body length (+0.42), tag: ssis (+0.33), posted on weekday 5 (+0.24), tag: replication (+0.20), tag: locking (+0.17), tag: partitioning (+0.17)
- Lowers risk: tag: t-sql (-0.52), tag: sql-server (-0.43), tag: join (-0.36), tag: select (-0.36), past answer rate of its tags (-0.34), tag: oracle (-0.22)

Words and phrases with the largest TF-IDF weights:

- Raises risk: `rds`, `issue`, `full text`, `replication`, `anyone`, `any`, `in`, `problem`, `on`, `index`
- Lowers risk: `select`, `column`, `dba`, `the database`, `clause`, `where`, `year`, `date`, `syntax`, `want`

Error analysis: [error_analysis.md](error_analysis.md). Every run: [experiments.csv](experiments.csv).
