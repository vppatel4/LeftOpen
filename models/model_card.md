# Model card: LeftOpen

## What it does

Given a new question on a technical Q&A site, it predicts the probability that the question will get **no answer within 24 hours** of being posted. Questions above the threshold go into a "needs attention" queue for helpers.

- Model: Logistic regression, TF-IDF + structured (scikit-learn pipeline saved with joblib as `models/lr_text.joblib`)
- Inputs (all known at posting time): title + body text (TF-IDF, words and 2-word phrases, 50k max), body/title length, code blocks, links, images, title ends with "?", number of tags, top-50 tag flags, tags' past 24h answer rates (only from questions whose outcome was already known), hour and weekday (UTC), asker's earlier questions and answers, and account age.
- Decision threshold: 0.175 (lowest cost on validation with C_fn = 5, C_fp = 1). Risk levels: high at or above 0.508 (the top 10.0% of validation scores), medium at or above the threshold, low below it.

## Data

- Database Administrators Stack Exchange data dump, 2026-06-30 (CC BY-SA 4.0).
- 105,626 questions from 2008-09 to 2026-06. The last 7 days were dropped because their 24h outcome is not final.
- Time-based split: train 2008-09 to 2019-08, validation 2019-08 to 2021-10, test 2021-10-24 to 2026-06-23.

## Metrics (test, scored once)

| Metric | Value |
|---|---|
| PR-AUC (main) | 0.563 (base rate 0.387) |
| ROC-AUC | 0.673 |
| Precision / recall at threshold | 42.5% / 91.9% |
| F1 at threshold | 0.581 |
| Precision@K (top 10.0% per day) | 59.5% |
| Recall@K | 23.4% |

## Limitations

- **One site.** Trained only on DBA Stack Exchange. Other communities have different helpers, norms and topics.
- **Drift.** The unanswered rate rose from 25% (train) to 39% (test) and keeps rising. Ranking held up, but probabilities are too low on recent data. It needs regular retraining and monitoring.
- **Text as first posted.** Title, body and tags come from the first revision in PostHistory.xml (17.7% of titles and 28.5% of tag sets were edited later). Using the edited versions instead would have leaked a little: test PR-AUC was 0.568 with edited text vs 0.563 with the original text.
- **The 24h label is a hard line.** An answer at 23h and one at 1 minute count the same.
- **Weak signal overall.** It ranks better than chance (about 1.5x the base rate) but makes many mistakes. With 5:1 costs it flags most questions.
- Deleted questions and answers are not in the dump.

## When NOT to use it

- To judge whether a question or an asker is good or bad. It predicts attention, not quality.
- To auto-close, hide or down-rank questions.
- On other sites or languages without retraining and re-checking.
- As a calibrated probability on current data without recalibrating on recent questions first.
