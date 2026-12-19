# Drift and cost check

Computed by `python -m leftopen.evaluation.drift` from the saved predictions of the final model (`lr_text`) at threshold 0.180 (C_fn=5, C_fp=1).

## Cost of three simple policies

| Split | Model at threshold | Flag everything | Flag nothing | Share flagged by model |
|---|---|---|---|---|
| validation | 10,250 | 11,277 | 22,825 | 75% |
| test | 10,186 | 9,718 | 30,625 | 82% |

## Calibration under drift

| Split | Mean predicted risk | Actual unanswered rate |
|---|---|---|
| validation | 29.8% | 28.8% |
| test | 34.1% | 38.7% |

## Test set by year

| Year | Questions | Actual rate | Mean predicted | PR-AUC | PR-AUC / base rate |
|---|---|---|---|---|---|
| 2021 | 1,021 | 30.2% | 30.0% | 0.435 | 1.44 |
| 2022 | 5,389 | 35.8% | 31.4% | 0.511 | 1.43 |
| 2023 | 4,477 | 37.3% | 33.8% | 0.544 | 1.46 |
| 2024 | 3,097 | 42.5% | 36.3% | 0.608 | 1.43 |
| 2025 | 1,466 | 46.7% | 39.7% | 0.648 | 1.39 |
| 2026 | 393 | 55.5% | 45.0% | 0.796 | 1.44 |
