"""Postgres storage: the triage queue and a log of every /predict call. Plain SQL, no ORM."""

import json
import os

import psycopg
from psycopg.rows import dict_row

SCHEMA = """
CREATE TABLE IF NOT EXISTS queue (
    id              BIGINT PRIMARY KEY,
    title           TEXT NOT NULL,
    excerpt         TEXT NOT NULL,
    tags            TEXT[] NOT NULL,
    posted_at       TIMESTAMP NOT NULL,
    risk            DOUBLE PRECISION NOT NULL,
    risk_level      TEXT NOT NULL,
    reasons         JSONB NOT NULL,
    actual_unanswered SMALLINT
);
CREATE INDEX IF NOT EXISTS queue_risk_idx ON queue (risk DESC);

CREATE TABLE IF NOT EXISTS predictions (
    id            BIGSERIAL PRIMARY KEY,
    input_hash    TEXT NOT NULL,
    risk          DOUBLE PRECISION NOT NULL,
    model_version TEXT NOT NULL,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
"""


class Store:
    def __init__(self, url: str | None = None):
        self.url = url or os.getenv(
            "DATABASE_URL", "postgresql://leftopen:leftopen@localhost:5432/leftopen"
        )

    def _conn(self):
        return psycopg.connect(self.url, row_factory=dict_row)

    def init(self) -> None:
        with self._conn() as c:
            c.execute(SCHEMA)

    def ping(self) -> bool:
        try:
            with self._conn() as c:
                c.execute("SELECT 1")
            return True
        except psycopg.Error:
            return False

    def log_prediction(self, input_hash: str, risk: float, model_version: str) -> None:
        with self._conn() as c:
            c.execute(
                "INSERT INTO predictions (input_hash, risk, model_version) VALUES (%s, %s, %s)",
                (input_hash, risk, model_version),
            )

    def queue(self, tag=None, risk_level=None, date_from=None, date_to=None, limit=50):
        sql = "SELECT * FROM queue WHERE TRUE"
        args: list = []
        if tag:
            sql += " AND %s = ANY(tags)"
            args.append(tag)
        if risk_level:
            sql += " AND risk_level = %s"
            args.append(risk_level)
        if date_from:
            sql += " AND posted_at >= %s"
            args.append(date_from)
        if date_to:
            sql += " AND posted_at < %s::date + 1"
            args.append(date_to)
        sql += " ORDER BY risk DESC LIMIT %s"
        args.append(limit)
        with self._conn() as c:
            return c.execute(sql, args).fetchall()

    def replace_queue(self, rows: list[dict]) -> None:
        with self._conn() as c:
            c.execute("TRUNCATE queue")
            with c.cursor() as cur:
                cur.executemany(
                    """INSERT INTO queue (id, title, excerpt, tags, posted_at, risk, risk_level,
                                          reasons, actual_unanswered)
                       VALUES (%(id)s, %(title)s, %(excerpt)s, %(tags)s, %(posted_at)s, %(risk)s,
                               %(risk_level)s, %(reasons)s, %(actual_unanswered)s)""",
                    [r | {"reasons": json.dumps(r["reasons"])} for r in rows],
                )
