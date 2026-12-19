"""Leakage guards: no future columns, and 'history' features only look at earlier rows."""

import pandas as pd

from leftopen.features.build import FORBIDDEN, build, feature_columns
from leftopen.features.history import asker_history, tag_history

T0 = pd.Timestamp("2024-01-01 00:00")


def h(hours):
    return T0 + pd.Timedelta(hours=hours)


def make_data():
    questions = pd.DataFrame(
        {
            "id": [1, 2, 3, 4],
            "created": [h(0), h(1), h(30), h(60)],
            "title": ["a?", "b", "c", "d?"],
            "body": ["<p>x</p>", "<pre>code</pre>", "<p>y</p>", "<p>z</p>"],
            "tags": [["sql"], ["sql"], ["sql", "index"], ["index"]],
            "owner_id": pd.array([10, 10, 20, 10], dtype="Int64"),
            "unanswered_24h": [1, 0, 1, 0],
        }
    )
    answers = pd.DataFrame(
        {"parent_id": [2], "created": [h(5)], "owner_id": pd.array([10], dtype="Int64")}
    )
    users = pd.DataFrame({"id": [10, 20], "created": [h(-48), h(29)]})
    return questions, answers, users


def test_no_forbidden_columns_in_features():
    q, a, u = make_data()
    feats, _ = build(q, a, u)
    cols = feature_columns(feats)
    assert not FORBIDDEN & set(cols)
    lowered = {c.lower() for c in cols}
    for bad in FORBIDDEN:
        assert bad.lower() not in lowered


def test_tag_rate_ignores_outcomes_not_yet_known():
    q, _, _ = make_data()
    th = tag_history(q)
    # question 2 is 1h after question 1: q1's 24h outcome is not known yet
    assert th.loc[2, "tag_count_min"] == 0
    # question 3 (posted at 30h) has the 'index' tag, which has no history yet
    assert th.loc[3, "tag_count_min"] == 0
    # for the sql tag at 30h: q1 (unanswered) and q2 (answered) are both known -> (1+1)/(2+2)
    assert th.loc[3, "tag_rate_mean"] == (0.5 + 0.5) / 2


def test_history_does_not_change_when_future_rows_are_added():
    q, a, u = make_data()
    before_tags = tag_history(q)
    before_asker = asker_history(q, a, u)

    future_q = pd.DataFrame(
        {
            "id": [99],
            "created": [h(500)],
            "title": ["f"],
            "body": [""],
            "tags": [["sql", "index"]],
            "owner_id": pd.array([10], dtype="Int64"),
            "unanswered_24h": [0],
        }
    )
    future_a = pd.DataFrame(
        {"parent_id": [99], "created": [h(501)], "owner_id": pd.array([10], dtype="Int64")}
    )
    q2 = pd.concat([q, future_q], ignore_index=True)
    a2 = pd.concat([a, future_a], ignore_index=True)

    after_tags = tag_history(q2).loc[before_tags.index]
    after_asker = asker_history(q2, a2, u).loc[before_asker.index]
    pd.testing.assert_frame_equal(before_tags, after_tags)
    pd.testing.assert_frame_equal(before_asker, after_asker)


def test_asker_history_counts_only_earlier_posts():
    q, a, u = make_data()
    ah = asker_history(q, a, u)
    assert ah.loc[1, "asker_prev_questions"] == 0
    assert ah.loc[2, "asker_prev_questions"] == 1
    assert ah.loc[4, "asker_prev_questions"] == 2
    # owner 10 answered at hour 5: not visible to q2 (hour 1), visible to q4 (hour 60)
    assert ah.loc[2, "asker_prev_answers"] == 0
    assert ah.loc[4, "asker_prev_answers"] == 1
    # account age in days at posting time
    assert ah.loc[1, "asker_account_age_days"] == 2
    assert round(ah.loc[3, "asker_account_age_days"], 4) == round(1 / 24, 4)


def test_split_is_ordered_by_time():
    q, a, u = make_data()
    feats, _ = build(q, a, u)
    order = {"train": 0, "val": 1, "test": 2}
    ranks = feats.sort_values("created")["split"].map(order)
    assert ranks.is_monotonic_increasing
