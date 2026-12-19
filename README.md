# LeftOpen: Predicting Which Technical Questions Go Unanswered

On Q&A and support forums, a lot of questions never get an answer, and the people who help can't read everything. I built LeftOpen to look at a question the moment it is posted and predict how likely it is to stay unanswered for 24 hours. The risky ones go into a "needs attention" queue so helpers can look at them first.

It is the same problem as a support team predicting which tickets will miss their response deadline (SLA). I wanted to practice the parts of applied ML that are easy to get wrong: building the label correctly, not leaking future information into the features, splitting by time instead of randomly, comparing against honest baselines, and picking a decision threshold from a cost tradeoff instead of defaulting to 0.5.

Everything runs locally for free: Python for the data and models, FastAPI + Postgres for serving, and a small React dashboard.

> Demo GIF: coming soon

| Triage queue | Threshold lab |
|---|---|
| ![Triage queue](docs/screenshots/queue.png) | ![Threshold lab](docs/screenshots/threshold-lab.png) |

![Model report](docs/screenshots/model-report.png)

## The data

- **Site:** [Database Administrators Stack Exchange](https://dba.stackexchange.com) (SQL Server, PostgreSQL, MySQL, Oracle, and so on)
- **Dump:** the Stack Exchange data dump of **2026-06-30**, from the copy on [archive.org](https://archive.org/details/stackexchange_20260630)
- **License:** CC BY-SA 4.0. The questions are by their authors on Stack Exchange; I only use them for this analysis, and every example in the app links back to the original post.
- **Size:** 105,626 questions and 142,610 answers from 2008-09 to 2026-06. 105,614 questions remain after dropping the last 7 days.
- **Unanswered within 24h:** 27.7% overall. The rate rises a lot over time: 19% in 2012, 47% in 2025.

`reports/data_check.md` has the counts, date range, time-to-first-answer distribution, sanity checks and raw examples I used to confirm the data is real.

## How it works

**Label.** For every question I take the earliest answer's timestamp. `unanswered_24h = 1` if there is no answer within 24 hours of posting. Questions from the last 7 days of the dump are dropped, because their outcome isn't final yet.

**Features** (all known at the moment the question is posted):
- **Text:** title + body with the HTML stripped, turned into TF-IDF word and 2-word-phrase features (50k max).
- **Structure:** title and body length, code blocks, links, images, whether the title ends with "?", number of tags.
- **Tags:** the top 50 tags as yes/no columns, plus each tag's past 24h answer rate.
- **Time:** hour of day and weekday (UTC).
- **Asker history:** earlier questions, earlier answers and account age at posting time.

### How I avoided leakage

- I never use columns that only exist later: `Score`, `ViewCount`, `AnswerCount`, `CommentCount`, `FavoriteCount`, `AcceptedAnswerId`, `ClosedDate`, `LastActivityDate`, `LastEditDate`, or the user's current reputation.
- A tag's past answer rate only counts questions whose 24h outcome was already known when the new question was posted, meaning questions posted at least 24 hours earlier.
- Asker history only counts posts made strictly before the question.
- The top 50 tags are picked from the training period only.
- `tests/test_no_leakage.py` fails if a forbidden column shows up in the features. It also adds fake *future* posts and checks that every earlier row's history features stay exactly the same.
- One leak I could not remove: the dump stores the *latest edited* title, body and tags, not the version at posting time. Fixing that needs `PostHistory.xml`.

**Split by time, not randomly.** Oldest 70% is train (2008-09 to 2019-08), the next 15% validation (to 2021-10), and the newest 15% test (2021-10 to 2026-06). Tuning uses `TimeSeriesSplit` inside the training rows. The test set was scored once, at the end. A random split would let the model learn from 2024 questions and then "predict" 2015 ones. With this much drift, that would hide how the model really behaves on new data.

## Results

Main metric: **PR-AUC**, because unanswered questions are the minority and what matters is ranking them above the rest. A model that ranks randomly gets a PR-AUC equal to the positive rate.

| Model | Val PR-AUC | Test PR-AUC | Test ROC-AUC |
|---|---|---|---|
| Baseline: same score for everyone | 0.288 | 0.387 | 0.500 |
| Baseline: long body OR rare tag | 0.323 | 0.418 | 0.556 |
| Logistic regression, structured features | 0.451 | 0.540 | 0.656 |
| **Logistic regression, TF-IDF + structured (final)** | **0.476** | **0.568** | **0.680** |
| LightGBM, TF-IDF + structured | 0.464 | 0.553 | 0.673 |

- Class weights (`class_weight="balanced"`, or `scale_pos_weight` for LightGBM) made no real difference to PR-AUC (within 0.002). I didn't use SMOTE: creating synthetic text examples by interpolating TF-IDF vectors doesn't produce realistic questions.
- LightGBM did not beat logistic regression on validation, so I kept the simpler model.
- On the test period the positive rate is 38.7%. The final model's PR-AUC of 0.568 is about 1.5x that.

Full numbers, permutation importance and coefficients are in [`reports/results.md`](reports/results.md). Every training run is logged in [`reports/experiments.csv`](reports/experiments.csv).

### How I chose the threshold

Missing a question that stays unanswered costs 5, and flagging one that would have been answered anyway costs 1. I tried every threshold on the **validation** set and kept the one with the lowest total cost: **0.18**. Then I applied it to the test set:

| At threshold 0.18 (test) | |
|---|---|
| Precision | 43.0% |
| Recall | 90.8% |
| Flagged per day | 7.9 |
| Confusion matrix | 5,561 caught, 564 missed, 7,366 false alarms, 2,352 correctly left alone |

With a 5:1 cost ratio, flagging is cheap, so the threshold ends up low and most questions get flagged. On validation this beat "flag everything" (cost 10,250 vs 11,277). On test it did **not** (10,186 vs 9,718): the unanswered rate had drifted up to 38.7%, and at that rate flagging almost everything is the cheapest option. The ranking itself held up. If helpers only review the top 10% of each day's questions, **60.2%** of those really went unanswered, compared with 38.7% if picked at random.

The model is well calibrated on validation (largest gap 5.8 points). On test it under-predicts (34.1% average predicted vs 38.7% actual), and the gap grows every year. [`reports/drift.md`](reports/drift.md) has the year-by-year table.

## Limitations

- **One site.** Trained only on DBA Stack Exchange. Other communities have different helpers and norms.
- **Historical data.** Deleted questions and answers aren't in the dump, and the text is the latest edited version.
- **The 24h definition is a hard line.** An answer at 23 hours and one at 1 minute count the same. A comment that solved the problem doesn't count as an answer.
- **Drift.** The unanswered rate keeps rising. Probabilities need recalibrating and the model needs retraining on recent data, plus monitoring for drift.
- **The signal is modest.** The model ranks clearly better than chance but makes many mistakes. [`reports/error_analysis.md`](reports/error_analysis.md) groups them into patterns.

## How to run it

You need Python 3.11, Node 20 and Docker.

```bash
# 1. Python environment
python -m venv .venv
source .venv/bin/activate              # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt && pip install -e .

# 2. Data and models (about an hour on my laptop, mostly training; the download is 334 MB)
make data       # download the dump, parse XML to parquet, build labels
python -m leftopen.data.check          # writes reports/data_check.md
make features   # leakage-safe features + time split
make train      # baselines, logistic regression, LightGBM (validation only)
make eval       # threshold, calibration, importance, test set once, reports

# 3. App: Postgres + API + dashboard, then load the queue with real test questions
make up
# dashboard: http://localhost:8080    API docs: http://localhost:8000/docs

# Tests and lint
make test
make lint
cd frontend && npm ci && npm test && npm run contrast
```

On Windows without `make`, run the commands listed under each target in the `Makefile`.

**API**

| Endpoint | What it does |
|---|---|
| `POST /predict` | Title, body, tags (optional posted time and asker stats) in; risk, risk level, flagged or not, top reasons out. Each call is logged to Postgres. |
| `GET /queue` | Scored test-set questions, highest risk first. Filter by tag, date and risk level. |
| `GET /model/report` | Test metrics, PR curve, confusion matrix, threshold, costs, drift. |
| `POST /simulate-threshold` | Precision, recall, flagged per day and total cost on test for a threshold or a pair of costs. |
| `GET /health` | Model and database status. |

## Tech stack

| Part | Tech | Why |
|---|---|---|
| Language | Python 3.11 | Standard for ML |
| Data | pandas, NumPy, `xml.etree.ElementTree.iterparse`, pyarrow | Streams the 494 MB XML without loading it all; parquet reloads fast |
| HTML cleaning | BeautifulSoup | Strips HTML and counts code blocks, links, images |
| ML | scikit-learn, LightGBM | Logistic regression, TF-IDF, time-based CV, metrics; gradient boosting for comparison |
| Notebook | Jupyter | EDA only (`notebooks/eda.ipynb`); real logic lives in `src/` |
| API | FastAPI, Pydantic, Uvicorn | Small typed API around the saved model |
| Database | PostgreSQL | Stores the triage queue and a log of predictions |
| Frontend | React, Vite, TypeScript, Recharts, CSS modules | Lightweight, custom look |
| Tests | pytest, Vitest | Labels, leakage, features, metrics, API, UI states |
| Running | Docker Compose, Makefile | One command per step |
| CI | GitHub Actions | ruff + pytest, plus frontend type check, tests and contrast check |

Explanations of single predictions use the logistic regression's coefficient × feature value. For LightGBM, `pred_contrib=True` gives the same kind of breakdown.
