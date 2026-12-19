import pandas as pd

from leftopen.data.labels import add_labels
from leftopen.data.parse import parse_tags

T0 = pd.Timestamp("2024-01-01 10:00")


def _questions(*times):
    return pd.DataFrame({"id": range(1, len(times) + 1), "created": list(times)})


def test_answer_within_24h_is_answered():
    q = _questions(T0)
    a = pd.DataFrame({"parent_id": [1], "created": [T0 + pd.Timedelta(hours=3)]})
    out = add_labels(q, a, dump_end=T0 + pd.Timedelta(days=30))
    assert out.loc[0, "unanswered_24h"] == 0


def test_late_or_missing_answer_is_unanswered():
    q = _questions(T0, T0)
    a = pd.DataFrame({"parent_id": [1], "created": [T0 + pd.Timedelta(hours=30)]})
    out = add_labels(q, a, dump_end=T0 + pd.Timedelta(days=30))
    assert out["unanswered_24h"].tolist() == [1, 1]


def test_uses_earliest_answer():
    q = _questions(T0)
    a = pd.DataFrame(
        {
            "parent_id": [1, 1],
            "created": [T0 + pd.Timedelta(hours=40), T0 + pd.Timedelta(hours=2)],
        }
    )
    out = add_labels(q, a, dump_end=T0 + pd.Timedelta(days=30))
    assert out.loc[0, "hours_to_first_answer"] == 2
    assert out.loc[0, "unanswered_24h"] == 0


def test_last_seven_days_are_dropped():
    end = T0 + pd.Timedelta(days=30)
    q = _questions(T0, end - pd.Timedelta(days=2))
    a = pd.DataFrame({"parent_id": [], "created": pd.to_datetime([])})
    out = add_labels(q, a, dump_end=end)
    assert out["id"].tolist() == [1]


def test_parse_tags_both_formats():
    assert parse_tags("|sql-server|index|") == ["sql-server", "index"]
    assert parse_tags("<sql-server><index>") == ["sql-server", "index"]
    assert parse_tags(None) == []
