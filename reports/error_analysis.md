# Error analysis

Final model: logistic regression on TF-IDF + structured features (`lr_text`), threshold 0.180
picked on validation for C_fn = 5, C_fp = 1. I read a random sample of 20 false positives and
20 false negatives from the test set (raw list: [`error_examples.md`](error_examples.md)).

At this threshold the model flags 82% of test questions, so false positives are common
(7,366) and false negatives are rare (564). That is what a 5:1 cost ratio asks for: if missing a
question is five times worse than a wasted look, flagging is cheap.

## False positives (flagged, but answered within 24 hours)

**1. Slow, but just inside the line (9 of 20).** Nine were answered after 9 to 23 hours
(for example 23.2h, 20.0h, 19.4h, 19.3h). The model was right that these would be slow. They
just made it under the 24-hour cut. A hard 24h label treats "answered at 23h" and "answered at
1 minute" as the same outcome, so some of these "errors" are really borderline cases.

**2. Barely over the threshold (9 of 20).** Nine had a risk between 0.18 and 0.25. With the
threshold at 0.18, a question only needs a small push to get flagged. These are the cost
tradeoff working as designed, not the model being confidently wrong.

**3. New askers who wrote good questions (11 of 20).** Eleven came from people with no earlier
questions on the site, usually with long, detailed bodies. "First question" and "long body" both
raise risk on average, but a clear, well-researched question from a newcomer still gets answered
fast (for example the Postgres `any_value` question, answered in 1.2 hours).

**4. Slow topics that got lucky.** Replication, availability groups, backups and partitioning
show up repeatedly. These tags have low past answer rates, but an expert happened to be online.

## False negatives (not flagged, but stayed unanswered)

**1. The model never says "definitely fine" (20 of 20).** Every missed question had a risk
between 0.10 and 0.18. The lowest scores the model gives are around 10%, so a "miss" here means
a question the model thought was low risk, not one it was sure about.

**2. Short questions in busy tags that people skipped (4 of 20).** For example "Can I allow
the `sa` user only from one IP?" (sql-server), "Will killing a MySQL ALTER lose my data?"
(mysql), and "How do I run MySQL 8 in MAMP?" (mysql). Busy tags and short bodies both lower the
score. But these are often unclear, environment-specific or near-duplicates, and the
signals that would show that (closing, downvotes, duplicate links) come from the future, so
the model can't use them.

**3. Niche products hiding under general tags (about 3 of 20).** A TDengine question tagged
only `query`, a Db2 connection question, and a SQLite time-series question. The tag
features see a common tag, while the rare product name lives only in the text, where a
handful of words doesn't move the score much.

**4. Missed by a little, answered later (10 of 20).** Half the false negatives were answered
eventually: three only a bit after the cut (25.4h, 34.3h, 38.3h), others days or months later.
The other 10 were never answered.

**5. Drift makes every score a bit too low.** The test period (2021-10 to 2026-06) has a 38.7%
unanswered rate, versus 25.1% in training. The model's average predicted risk on test is 34.1%.
It under-predicts more each year (2026: 45.0% predicted vs 55.5% actual; see
[`drift.md`](drift.md)), which pushes borderline unanswered questions under the threshold.

## What I would try next

- Use `PostHistory.xml` to get each question's **original** title, body and tags (the dump
  has the latest edited versions).
- Retrain or recalibrate on recent data regularly, because the base rate keeps rising.
- A softer target (hours until first answer, or answered within 6h / 24h / 7d) would stop
  counting 23h-vs-25h as a full hit or miss.
- Use capacity instead of cost when helpers are limited: the top 10% per day has 60.2%
  precision on test, against a 38.7% base rate.
