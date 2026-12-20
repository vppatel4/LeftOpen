"""Build the feature row for one brand new question (used by the API).

It produces exactly the same columns as training, using tag history as of the end of the
data and the asker stats the caller provides (0 if unknown).
"""

from datetime import datetime, timezone

import pandas as pd

from leftopen.features.build import STRUCT_COLS
from leftopen.features.text import html_stats, render_markdown


def question_row(
    title: str,
    body: str,
    tags: list[str],
    serving: dict,
    posted_at: datetime | None = None,
    asker_prev_questions: int = 0,
    asker_prev_answers: int = 0,
    asker_account_age_days: float = 0.0,
) -> pd.DataFrame:
    posted_at = posted_at or datetime.now(timezone.utc)
    if posted_at.tzinfo is not None:  # training timestamps are UTC
        posted_at = posted_at.astimezone(timezone.utc)
    stats = html_stats(render_markdown(body))  # same as training: Markdown (or HTML) in
    tags = [t.strip().lower() for t in tags if t.strip()]

    rates, counts = [], []
    for t in tags:
        n, answered = serving["tag_stats"].get(t, [0, 0])
        rates.append((answered + 1) / (n + 2))
        counts.append(n)

    row = {
        "text": f"{title} {stats['text']}",
        "title_len": len(title),
        "body_len": len(stats["text"]),
        "n_code_blocks": stats["n_code_blocks"],
        "n_links": stats["n_links"],
        "n_images": stats["n_images"],
        "title_ends_q": int(title.strip().endswith("?")),
        "n_tags": len(tags),
        "tag_rate_mean": sum(rates) / len(rates) if rates else 0.5,
        "tag_rate_min": min(rates) if rates else 0.5,
        "tag_count_min": min(counts) if counts else 0,
        "hour": posted_at.hour,
        "day_of_week": posted_at.weekday(),
        "asker_prev_questions": asker_prev_questions,
        "asker_prev_answers": asker_prev_answers,
        "asker_account_age_days": asker_account_age_days,
    }
    for t in serving["top_tags"]:
        row[f"tag_{t}"] = int(t in tags)
    df = pd.DataFrame([row])
    return df[["text"] + STRUCT_COLS + [f"tag_{t}" for t in serving["top_tags"]]]
