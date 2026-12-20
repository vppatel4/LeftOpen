# Drift and cost check

Computed by `python -m leftopen.evaluation.drift` from the saved predictions of the final model (`lr_text`) at threshold 0.175 (C_fn=5, C_fp=1).

## Cost of three simple policies

| Split | Model at threshold | Flag everything | Flag nothing | Share flagged by model |
|---|---|---|---|---|
| validation | 10,340 | 11,277 | 22,825 | 77% |
| test | 10,110 | 9,718 | 30,625 | 84% |

## Calibration under drift

| Split | Mean predicted risk | Actual unanswered rate |
|---|---|---|
| validation | 29.5% | 28.8% |
| test | 33.8% | 38.7% |

## Test set by year

| Year | Questions | Actual rate | Mean predicted | PR-AUC | PR-AUC / base rate |
|---|---|---|---|---|---|
| 2021 | 1,021 | 30.2% | 29.9% | 0.422 | 1.40 |
| 2022 | 5,389 | 35.8% | 31.1% | 0.507 | 1.42 |
| 2023 | 4,477 | 37.3% | 33.5% | 0.535 | 1.43 |
| 2024 | 3,097 | 42.5% | 36.2% | 0.607 | 1.43 |
| 2025 | 1,466 | 46.7% | 39.7% | 0.645 | 1.38 |
| 2026 | 393 | 55.5% | 44.6% | 0.784 | 1.41 |
