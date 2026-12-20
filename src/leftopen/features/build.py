"""Build the leakage-safe feature table and the time based split.

Usage:
    python -m leftopen.features.build
"""

import json

import numpy as np
import pandas as pd

from leftopen import config
from leftopen.features.history import asker_history, tag_history
from leftopen.features.text import html_stats

# Columns from the dump that come from the future. They must never be features.
FORBIDDEN = {
    "Score", "ViewCount", "AnswerCount", "CommentCount", "FavoriteCount",
    "AcceptedAnswerId", "ClosedDate", "LastActivityDate", "LastEditDate", "Reputation",
    # our own label columns
    "first_answer_at", "hours_to_first_answer", "unanswered_24h",
    # whether the question was edited later (only kept for the data check)
    "title_edited", "tags_edited", "original_text",
}

STRUCT_COLS = [
    "title_len", "body_len", "n_code_blocks", "n_links", "n_images", "title_ends_q",
    "n_tags", "tag_rate_mean", "tag_rate_min", "tag_count_min",
    "hour", "day_of_week",
    "asker_prev_questions", "asker_prev_answers", "asker_account_age_days",
]


def feature_columns(df: pd.DataFrame) -> list[str]:
    """Columns the models are allowed to use: text + structure + top tag flags."""
    return ["text"] + STRUCT_COLS + [c for c in df.columns if c.startswith("tag_") and
                                     c not in STRUCT_COLS]


def structure_features(questions: pd.DataFrame) -> pd.DataFrame:
    stats = pd.DataFrame([html_stats(b) for b in questions["body"]], index=questions.index)
    out = pd.DataFrame(index=questions.index)
    title = questions["title"].fillna("")
    out["text"] = title + " " + stats["text"]
    out["title_len"] = title.str.len()
    out["body_len"] = stats["text"].str.len()
    out["n_code_blocks"] = stats["n_code_blocks"]
    out["n_links"] = stats["n_links"]
    out["n_images"] = stats["n_images"]
    out["title_ends_q"] = title.str.strip().str.endswith("?").astype(int)
    out["n_tags"] = questions["tags"].apply(len)
    out["hour"] = questions["created"].dt.hour
    out["day_of_week"] = questions["created"].dt.dayofweek
    return out


def time_split(n: int) -> np.ndarray:
    """Rows must already be sorted oldest -> newest."""
    n_train = int(n * config.TRAIN_FRAC)
    n_val = int(n * config.VAL_FRAC)
    split = np.array(["test"] * n, dtype=object)
    split[:n_train] = "train"
    split[n_train : n_train + n_val] = "val"
    return split


def tag_columns(tags: pd.Series, top: list[str]) -> pd.DataFrame:
    cols = {f"tag_{t}": tags.apply(lambda ts, t=t: int(t in ts)) for t in top}
    return pd.DataFrame(cols, index=tags.index)


def build(questions, answers, users) -> tuple[pd.DataFrame, list[str]]:
    q = questions.sort_values(["created", "id"], kind="stable").reset_index(drop=True)
    feats = structure_features(q).set_index(q["id"])
    feats = feats.join(tag_history(q)).join(asker_history(q, answers, users))
    feats = feats.reset_index()
    feats.insert(1, "created", q["created"])
    feats["tags"] = q["tags"]
    feats["split"] = time_split(len(q))
    feats["unanswered_24h"] = q["unanswered_24h"]

    # top tags are picked from the training rows only
    train_tags = q.loc[feats["split"] == "train", "tags"].explode()
    top = train_tags.value_counts().head(config.TOP_N_TAGS).index.tolist()
    feats = pd.concat([feats, tag_columns(q["tags"], top)], axis=1)
    return feats, top


def main() -> None:
    p = config.PROCESSED_DIR
    questions = pd.read_parquet(p / "questions.parquet")
    answers = pd.read_parquet(p / "answers.parquet")
    users = pd.read_parquet(p / "users.parquet")
    print(f"building features for {len(questions):,} questions ...")
    feats, top = build(questions, answers, users)
    feats.to_parquet(p / "features.parquet", index=False)
    (p / "top_tags.json").write_text(json.dumps(top))

    # tag history as of the end of the data, used by the API for brand new questions
    pairs = questions[["tags", "unanswered_24h"]].explode("tags").dropna()
    stats = pairs.groupby("tags")["unanswered_24h"].agg(["size", "sum"])
    tag_stats = {t: [int(r["size"]), int(r["size"] - r["sum"])] for t, r in stats.iterrows()}
    config.MODELS_DIR.mkdir(exist_ok=True)
    (config.MODELS_DIR / "serving.json").write_text(json.dumps({
        "top_tags": top, "tag_stats": tag_stats,
    }))
    summary = feats.groupby("split").agg(
        rows=("id", "size"),
        start=("created", "min"),
        end=("created", "max"),
        unanswered=("unanswered_24h", "mean"),
    )
    print(summary)


if __name__ == "__main__":
    main()
