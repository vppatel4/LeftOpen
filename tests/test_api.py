"""API tests with a tiny model trained on synthetic rows and an in-memory store (no Postgres)."""

import json
from datetime import datetime

import joblib
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from api.main import create_app
from api.service import ModelService, Paths
from leftopen.features.serving import question_row
from leftopen.models.pipelines import lr_structured

SERVING = {"top_tags": ["sql-server", "postgresql"], "tag_stats": {"sql-server": [100, 70]}}


class FakeStore:
    def __init__(self):
        self.logged = []
        self.rows = [
            {"id": 1, "title": "Slow join", "excerpt": "My join...", "tags": ["sql-server"],
             "posted_at": datetime(2026, 5, 1, 10), "risk": 0.8, "risk_level": "high",
             "reasons": [], "actual_unanswered": 1},
            {"id": 2, "title": "Index?", "excerpt": "Which index", "tags": ["postgresql"],
             "posted_at": datetime(2026, 5, 2, 10), "risk": 0.2, "risk_level": "low",
             "reasons": [], "actual_unanswered": 0},
        ]

    def ping(self):
        return True

    def log_prediction(self, h, risk, version):
        self.logged.append((h, risk, version))

    def queue(self, tag=None, risk_level=None, date_from=None, date_to=None, limit=50):
        rows = [r for r in self.rows if (not tag or tag in r["tags"])
                and (not risk_level or r["risk_level"] == risk_level)]
        return sorted(rows, key=lambda r: -r["risk"])[:limit]


@pytest.fixture(scope="module")
def artifacts(tmp_path_factory):
    d = tmp_path_factory.mktemp("artifacts")
    rng = np.random.default_rng(0)
    rows = []
    for i in range(80):
        code = i % 2
        rows.append(question_row(
            f"question {i}", "<pre>x</pre>" * code + "<p>text</p>", ["sql-server"], SERVING,
            datetime(2026, 1, 1 + i % 28, i % 24),
        ))
    X = pd.concat(rows, ignore_index=True)
    y = (X["n_code_blocks"] == 0).astype(int).to_numpy()
    tag_cols = [f"tag_{t}" for t in SERVING["top_tags"]]
    model = lr_structured(tag_cols, balanced=False).fit(X, y)
    joblib.dump(model, d / "lr_struct.joblib")
    (d / "serving.json").write_text(json.dumps(SERVING))
    (d / "metrics.json").write_text(json.dumps({
        "model": "lr_struct", "threshold": 0.5, "high_cutoff": 0.8, "cost_fn": 5, "cost_fp": 1,
        "comparison": [], "test": {"pr_auc": 0.5},
    }))
    created = pd.date_range("2026-03-01", periods=40, freq="6h")
    p = rng.random(40)
    pd.DataFrame({"id": range(40), "created": created, "y": (p > 0.5).astype(int),
                  "score": p}).to_parquet(d / "test_preds.parquet")
    pd.DataFrame({"id": range(40), "y": (p > 0.4).astype(int), "lr_struct": p}).to_parquet(
        d / "val_preds.parquet")
    return Paths(models=d, reports=d, processed=d)


@pytest.fixture()
def client(artifacts):
    store = FakeStore()
    app = create_app(ModelService(artifacts), store)
    c = TestClient(app)
    c.store = store
    return c


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["model_loaded"] is True


def test_predict_returns_risk_and_reasons_and_logs(client):
    r = client.post("/predict", json={"title": "Why is my query slow?",
                                      "body": "<p>No code here</p>", "tags": ["sql-server"]})
    assert r.status_code == 200
    body = r.json()
    assert 0 <= body["risk"] <= 1
    assert body["risk_level"] in {"high", "medium", "low"}
    assert body["flagged"] == (body["risk"] >= body["threshold"])
    assert 1 <= len(body["reasons"]) <= 5
    assert len(client.store.logged) == 1


def test_code_block_lowers_risk(client):
    no_code = client.post("/predict", json={"title": "t", "body": "<p>a</p>"}).json()["risk"]
    code = client.post("/predict", json={"title": "t", "body": "<pre>x</pre>"}).json()["risk"]
    assert code < no_code


def test_predict_validates_input(client):
    assert client.post("/predict", json={"title": ""}).status_code == 422
    assert client.post("/predict", json={"title": "x", "tags": ["a"] * 6}).status_code == 422


def test_queue_sorted_and_filtered(client):
    rows = client.get("/queue").json()
    assert [r["id"] for r in rows] == [1, 2]
    assert [r["id"] for r in client.get("/queue?risk_level=low").json()] == [2]
    assert client.get("/queue?risk_level=nope").status_code == 422


def test_simulate_threshold(client):
    low = client.post("/simulate-threshold", json={"threshold": 0.1}).json()
    high = client.post("/simulate-threshold", json={"threshold": 0.9}).json()
    assert low["recall"] >= high["recall"]
    assert low["flagged_per_day"] >= high["flagged_per_day"]
    by_cost = client.post("/simulate-threshold", json={"cost_fn": 10, "cost_fp": 1}).json()
    assert 0 <= by_cost["threshold"] <= 1.0 + 1e-6


def test_model_report(client):
    r = client.get("/model/report").json()
    assert r["model"] == "lr_struct"
    assert r["threshold"] == 0.5
