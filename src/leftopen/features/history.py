"""Features that look back in time. Every one of them uses only rows from BEFORE the question.

- tag history: how often questions with the same tag got answered in 24h,
  using only questions whose 24h outcome was already known (posted >= 24h earlier).
- asker history: how many questions / answers the asker had posted before,
  and how old their account was.
"""

import pandas as pd

from leftopen import config


def tag_history(questions: pd.DataFrame) -> pd.DataFrame:
    """Per question: mean and min past answer rate over its tags, and the past count of its
    rarest tag.

    A past question only counts once its 24h outcome is known, i.e. it was posted at least
    ANSWER_WINDOW_HOURS before the current question. Rates use Laplace smoothing
    ((answered + 1) / (n + 2)) so a tag with very few past questions gets a rate near 50%
    instead of an extreme 0% or 100%.
    """
    window = pd.Timedelta(hours=config.ANSWER_WINDOW_HOURS)
    pairs = (
        questions[["id", "created", "tags", "unanswered_24h"]]
        .explode("tags")
        .dropna(subset=["tags"])
        .rename(columns={"tags": "tag"})
        .sort_values("created", kind="stable")
    )
    pairs["answered"] = 1 - pairs["unanswered_24h"]

    # running totals per tag, in time order: "after this question, the tag had n / answered"
    history = pairs[["tag", "created", "answered"]].copy()
    history["n_past"] = history.groupby("tag").cumcount() + 1
    history["answered_past"] = history.groupby("tag")["answered"].cumsum()
    history = history.rename(columns={"created": "known_at"})
    history["known_at"] = history["known_at"] + window  # outcome is known 24h after posting

    # for each (question, tag), take the latest running total that was known before posting
    lookup = pd.merge_asof(
        pairs[["id", "created", "tag"]].sort_values("created"),
        history[["tag", "known_at", "n_past", "answered_past"]].sort_values("known_at"),
        left_on="created",
        right_on="known_at",
        by="tag",
        direction="backward",
        allow_exact_matches=False,
    )
    lookup[["n_past", "answered_past"]] = lookup[["n_past", "answered_past"]].fillna(0)
    lookup["rate"] = (lookup["answered_past"] + 1) / (lookup["n_past"] + 2)

    agg = lookup.groupby("id").agg(
        tag_rate_mean=("rate", "mean"),
        tag_rate_min=("rate", "min"),
        tag_count_min=("n_past", "min"),
    )
    out = questions[["id"]].merge(agg, left_on="id", right_index=True, how="left")
    out["tag_rate_mean"] = out["tag_rate_mean"].fillna(0.5)
    out["tag_rate_min"] = out["tag_rate_min"].fillna(0.5)
    out["tag_count_min"] = out["tag_count_min"].fillna(0)
    return out.set_index("id")


def asker_history(
    questions: pd.DataFrame, answers: pd.DataFrame, users: pd.DataFrame
) -> pd.DataFrame:
    """Per question: the asker's earlier questions, earlier answers and account age in days.

    Questions with no owner (the account was deleted later) get 0 for all three.
    """
    q = questions[["id", "created", "owner_id"]].sort_values(["created", "id"], kind="stable")

    # earlier questions by the same asker (strictly earlier timestamps)
    has_owner = q["owner_id"].notna()
    q["asker_prev_questions"] = 0
    owned = q[has_owner]
    first_rank = owned.groupby(["owner_id", "created"]).cumcount()
    q.loc[has_owner, "asker_prev_questions"] = (owned.groupby("owner_id").cumcount() - first_rank)

    # earlier answers by the same asker: running count of their answers, looked up by time
    a = answers.dropna(subset=["owner_id"])[["owner_id", "created"]].sort_values("created")
    a = a.assign(n=a.groupby("owner_id").cumcount() + 1)
    looked = pd.merge_asof(
        owned[["id", "created", "owner_id"]].sort_values("created"),
        a,
        on="created",
        by="owner_id",
        direction="backward",
        allow_exact_matches=False,
    )
    q = q.merge(looked[["id", "n"]], on="id", how="left")
    q["asker_prev_answers"] = q["n"].fillna(0).astype(int)

    # account age at posting time
    u = users.rename(columns={"id": "owner_id", "created": "account_created"})
    q = q.merge(u, on="owner_id", how="left")
    age = (q["created"] - q["account_created"]).dt.total_seconds() / 86400
    q["asker_account_age_days"] = age.clip(lower=0).fillna(0)

    cols = ["asker_prev_questions", "asker_prev_answers", "asker_account_age_days"]
    return q.set_index("id")[cols]
