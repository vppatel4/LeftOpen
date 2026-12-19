"""FastAPI app.

Run locally:
    uvicorn api.main:app --reload
"""

import logging
import os
from datetime import date
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from api.schemas import (
    PredictRequest,
    PredictResponse,
    QueueItem,
    SimulateRequest,
    SimulateResponse,
)
from api.service import ModelService, input_hash

log = logging.getLogger("leftopen.api")


def create_app(service=None, store=None) -> FastAPI:
    app = FastAPI(title="LeftOpen API", version="1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173").split(","),
        allow_methods=["*"],
        allow_headers=["*"],
    )
    state = {"service": service, "store": store}

    def get_service() -> ModelService:
        if state["service"] is None:
            state["service"] = ModelService()
        return state["service"]

    def get_store():
        if state["store"] is None:
            from api.db import Store

            state["store"] = Store()
            state["store"].init()
        return state["store"]

    @app.get("/health")
    def health():
        try:
            version = get_service().version
            model_ok = True
        except Exception:  # model files missing
            version, model_ok = None, False
        try:
            db_ok = get_store().ping()
        except Exception:
            db_ok = False
        return {"status": "ok" if model_ok and db_ok else "degraded",
                "model_loaded": model_ok, "model_version": version, "database": db_ok}

    @app.post("/predict", response_model=PredictResponse)
    def predict(req: PredictRequest, svc: ModelService = Depends(get_service)):
        asker = req.asker.model_dump() if req.asker else None
        out = svc.predict(req.title, req.body, req.tags, req.posted_at, asker)
        try:
            get_store().log_prediction(
                input_hash(req.title, req.body, req.tags), out["risk"], out["model_version"]
            )
        except Exception as e:  # a logging failure should not block the prediction
            log.warning("could not log prediction: %s", e)
        return out

    @app.get("/queue", response_model=list[QueueItem])
    def queue(
        tag: str | None = None,
        risk_level: Literal["high", "medium", "low"] | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        limit: int = Query(50, ge=1, le=500),
    ):
        try:
            return get_store().queue(tag, risk_level, date_from, date_to, limit)
        except Exception as e:
            raise HTTPException(503, f"database unavailable: {e}") from e

    @app.get("/model/report")
    def report(svc: ModelService = Depends(get_service)):
        r = svc.report
        keys = ["model", "threshold", "high_cutoff", "cost_fn", "cost_fp", "review_frac",
                "test", "comparison", "pr_curve", "calibration", "calibration_max_gap",
                "permutation_importance", "lr_coefficients", "lr_text_words", "test_rows",
                "test_days", "test_positive_rate", "test_start", "test_end",
                "best_on_validation", "best_lr", "lr_gap", "costs", "test_by_year"]
        return {k: r.get(k) for k in keys}

    @app.post("/simulate-threshold", response_model=SimulateResponse)
    def simulate(req: SimulateRequest, svc: ModelService = Depends(get_service)):
        return svc.simulate(req.threshold, req.cost_fn, req.cost_fp)

    return app


app = create_app()
