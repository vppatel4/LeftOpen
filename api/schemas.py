from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class AskerStats(BaseModel):
    asker_prev_questions: int = Field(0, ge=0)
    asker_prev_answers: int = Field(0, ge=0)
    asker_account_age_days: float = Field(0, ge=0)


class PredictRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=300)
    body: str = Field("", max_length=50_000)
    tags: list[str] = Field(default_factory=list, max_length=5)
    posted_at: datetime | None = None
    asker: AskerStats | None = None


class Reason(BaseModel):
    feature: str
    effect: float
    direction: Literal["raises risk", "lowers risk"]


class PredictResponse(BaseModel):
    risk: float
    risk_level: Literal["high", "medium", "low"]
    flagged: bool
    threshold: float
    reasons: list[Reason]
    model_version: str


class QueueItem(BaseModel):
    id: int
    title: str
    excerpt: str
    tags: list[str]
    posted_at: datetime
    risk: float
    risk_level: Literal["high", "medium", "low"]
    reasons: list[Reason]
    actual_unanswered: int | None = None


class SimulateRequest(BaseModel):
    threshold: float | None = Field(None, ge=0, le=1)
    cost_fn: float | None = Field(None, gt=0)
    cost_fp: float | None = Field(None, gt=0)


class SimulateResponse(BaseModel):
    threshold: float
    precision: float
    recall: float
    f1: float
    flagged_per_day: float
    total_cost: float
    cost_fn: float
    cost_fp: float
    confusion: dict[str, int]
