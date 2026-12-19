"""Load a sample of real test-set questions, with their predictions, into Postgres.

Usage:
    python -m api.seed            # 600 questions from the newest week(s) of the test set
"""

import argparse

import pandas as pd

from api.db import Store
from api.service import ModelService, Paths
from leftopen.features.build import feature_columns
from leftopen.models.explain import top_reasons


def main(n: int) -> None:
    paths = Paths()
    svc = ModelService(paths)
    feats = pd.read_parquet(paths.processed / "features.parquet")
    test = feats[feats["split"] == "test"].sort_values("created").tail(n)
    scores = pd.read_parquet(paths.processed / "test_preds.parquet").set_index("id")["score"]
    titles = pd.read_parquet(paths.processed / "questions.parquet", columns=["id", "title"])
    test = test.merge(titles, on="id", how="left")

    cols = feature_columns(feats)
    reasons = top_reasons(svc.model, test[cols], k=5)
    rows = []
    for (_, r), why in zip(test.iterrows(), reasons, strict=True):
        risk = float(scores[r["id"]])
        body = r["text"][len(r["title"]) + 1:] if r["text"].startswith(r["title"]) else r["text"]
        rows.append({
            "id": int(r["id"]),
            "title": r["title"],
            "excerpt": body[:400],
            "tags": list(r["tags"]),
            "posted_at": r["created"].to_pydatetime(),
            "risk": risk,
            "risk_level": svc.risk_level(risk),
            "reasons": why,
            "actual_unanswered": int(r["unanswered_24h"]),
        })
    store = Store()
    store.init()
    store.replace_queue(rows)
    print(f"seeded {len(rows)} questions into the queue")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("-n", type=int, default=600)
    main(ap.parse_args().n)
