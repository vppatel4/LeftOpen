"""Original (first revision) text replaces the later edited version."""

from datetime import datetime

import pandas as pd

from leftopen.data.parse import parse_initial_revisions, use_original_text
from leftopen.features.serving import question_row
from leftopen.features.text import html_stats, render_markdown

HISTORY = """<?xml version="1.0" encoding="utf-8"?>
<posthistory>
  <row Id="1" PostHistoryTypeId="1" PostId="10"
       Text="slow query" />
  <row Id="2" PostHistoryTypeId="2" PostId="10" CreationDate="2024-01-01T10:00:00"
       Text="my query is slow&#xA;&#xA;    SELECT 1;" />
  <row Id="3" PostHistoryTypeId="3" PostId="10"
       Text="&lt;mysql&gt;" />
  <row Id="4" PostHistoryTypeId="4" PostId="10" CreationDate="2024-01-03T10:00:00"
       Text="Why is my MySQL query slow?" />
  <row Id="5" PostHistoryTypeId="2" PostId="99"
       Text="an answer" />
</posthistory>
"""


def test_initial_revisions_only_for_questions(tmp_path):
    path = tmp_path / "PostHistory.xml"
    path.write_text(HISTORY, encoding="utf-8")
    df = parse_initial_revisions(path, {10})
    assert df["id"].tolist() == [10]
    row = df.iloc[0]
    assert row["title0"] == "slow query"  # the initial title, not the later edit (type 4)
    assert row["tags0"] == ["mysql"]
    assert "SELECT 1;" in row["body0"]


def test_use_original_text_replaces_edited_versions():
    questions = pd.DataFrame({
        "id": [10, 11],
        "title": ["Why is my MySQL query slow?", "untouched"],
        "body": ["<p>edited body</p><pre>SELECT 1;</pre>", "<p>current</p>"],
        "tags": [["mysql", "performance"], ["oracle"]],
    })
    initial = pd.DataFrame({
        "id": [10], "title0": ["slow query"], "body0": ["my query is slow"],
        "tags0": [["mysql"]],
    })
    out = use_original_text(questions, initial).set_index("id")
    assert out.loc[10, "title"] == "slow query"
    assert out.loc[10, "tags"] == ["mysql"]
    assert html_stats(out.loc[10, "body"])["n_code_blocks"] == 0  # code was added by an edit
    assert out.loc[10, "title_edited"] == 1 and out.loc[10, "tags_edited"] == 1
    # no history -> keep the current version
    assert out.loc[11, "title"] == "untouched" and out.loc[11, "original_text"] == 0


def test_markdown_structure_counts():
    html = render_markdown("see https://x.com\n\n    SELECT 1;\n\n![plan](p.png)")
    s = html_stats(html)
    assert (s["n_code_blocks"], s["n_links"], s["n_images"]) == (1, 1, 1)


def test_api_row_accepts_markdown_and_html():
    serving = {"top_tags": [], "tag_stats": {}}
    when = datetime(2024, 1, 1)
    md = question_row("t", "```\nSELECT 1;\n```", [], serving, when)
    html = question_row("t", "<pre><code>SELECT 1;</code></pre>", [], serving, when)
    assert md.loc[0, "n_code_blocks"] == 1
    assert html.loc[0, "n_code_blocks"] == 1
