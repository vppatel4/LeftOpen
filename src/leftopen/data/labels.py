"""Build the target: unanswered_24h."""

import pandas as pd

from leftopen import config


def add_labels(
    questions: pd.DataFrame,
    answers: pd.DataFrame,
    dump_end: pd.Timestamp,
    window_hours: int = config.ANSWER_WINDOW_HOURS,
    drop_last_days: int = config.DROP_LAST_DAYS,
) -> pd.DataFrame:
    """Add first_answer_at, hours_to_first_answer and unanswered_24h to each question.

    unanswered_24h = 1 when there is no answer within `window_hours` of posting.
    Questions posted in the last `drop_last_days` before the dump end are removed,
    because their 24 hour outcome might not be finished yet.
    """
    first = answers.groupby("parent_id")["created"].min().rename("first_answer_at")
    q = questions.merge(first, left_on="id", right_index=True, how="left")

    delta = q["first_answer_at"] - q["created"]
    q["hours_to_first_answer"] = delta.dt.total_seconds() / 3600
    answered_in_time = q["hours_to_first_answer"] <= window_hours
    q["unanswered_24h"] = (~answered_in_time).astype(int)

    cutoff = dump_end - pd.Timedelta(days=drop_last_days)
    return q[q["created"] <= cutoff].reset_index(drop=True)
