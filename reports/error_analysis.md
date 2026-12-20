# Error analysis

Final model: logistic regression on TF-IDF + structured features (`lr_text`), trained on the
text as originally posted. Threshold 0.175, picked on validation for C_fn = 5, C_fp = 1. I read
a random sample of 20 false positives and 20 false negatives from the test set (raw list:
[`error_examples.md`](error_examples.md)).

At this threshold the model flags 84% of test questions, so false positives are common
(7,615) and false negatives are rare (499). That is what a 5:1 cost ratio asks for: if missing a
question is five times worse than a wasted look, flagging is cheap.

## False positives (flagged, but answered within 24 hours)

**1. Admin and infrastructure problems that happened to get help (10 of 20).** Binary logs
and backups, a full transaction-log drive, corruption errors (824), availability groups,
replication design, a Cassandra cluster, phpMyAdmin under XAMPP, mysqldump hanging on Ubuntu.
These topics have low past answer rates, and words like "replication", "backup" and "error" push
the score up, but an expert was online this time.

**2. First questions from new askers (13 of 20).** "No earlier questions" raises risk on
average, but many newcomers wrote clear, detailed posts and were answered within hours.

**3. Slow, but inside the line (8 of 20).** Eight were answered after 6 to 17 hours (two at
17.2h). The model was right that they would be slow. The 24-hour cut treats these the same as
an answer after one minute.

**4. Just above the threshold (6 of 20).** Six had a risk between 0.18 and 0.26. With the
threshold at 0.175, a small push is enough to flag a question. That is the cost tradeoff by
design, not a confident mistake.

## False negatives (not flagged, but stayed unanswered)

**1. The model never says "definitely fine" (20 of 20).** Every miss scored between 0.11 and
0.17. Its lowest scores sit around 10%, so a miss is a question it rated as low risk, not one it
was sure about.

**2. "How do I write this query" questions in big tags (about 12 of 20).** PostgreSQL, MySQL,
SQL Server and Oracle questions about JSON, UNNEST, GROUP BY, date logic or a constraint. In
the training years these were the fastest to get answered (popular tags, query-writing words
like "select" and "join" lower the risk). In 2022-2026 many waited a day or more. Helpers
seem to skip routine query questions more than they used to, so the model's old pattern is
out of date. This is drift, not a bug in the code.

**3. Code pasted without code formatting (about 5 of 20).** SQL, JSON or tables typed as plain
text (or a code fence on the same line as other text), so "code blocks = 0" even though the post
is full of code. The model reads this as a short, simple question.

**4. Missed by a little, answered later (13 of 20).** Five were answered between 24.4 and
29.9 hours, just past the cut. Eight more were answered days or weeks later. Seven were never
answered.

**5. Rare tags that still scored low (3 of 20).** Azure Synapse (13 earlier questions),
SQL Server blob storage (34), multi-instance disk layout (27). Other parts of these posts
(clear title, a familiar main tag) pulled the score down.

## Drift, in one line

The test period (2021-10 to 2026-06) has a 38.7% unanswered rate, against 25.1% in training.
The model's average predicted risk on test is 33.8%, and it falls further behind each year (see
[`drift.md`](drift.md)). That pushes borderline unanswered questions under the threshold.

## What I would try next

- Retrain or recalibrate on recent data regularly, because the base rate keeps rising and the
  "routine query questions are safe" pattern no longer holds.
- A softer target (hours until first answer, or 6h / 24h / 7d buckets) instead of a hard 24h
  line.
- A feature for "looks like code but isn't formatted as code" (for example SQL keywords outside
  code blocks).
- When helpers are limited, rank by risk instead of using the cost threshold: the top 10% per
  day has 59.5% precision on test, against a 38.7% base rate.
