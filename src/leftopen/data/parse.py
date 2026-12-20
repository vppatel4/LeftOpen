"""Stream Posts.xml and Users.xml into small pandas tables.

The XML files have one <row .../> per post or user. iterparse reads them one row at a
time and we clear each row after reading it, so memory stays low even for big files.
Only columns known at posting time are kept (plus ids needed to join tables).
"""

import xml.etree.ElementTree as ET
from pathlib import Path

import pandas as pd

from leftopen.features.text import render_markdown

QUESTION = "1"
ANSWER = "2"


def parse_tags(raw: str | None) -> list[str]:
    """Tags look like '|sql-server|index|' (new dumps) or '<sql-server><index>' (old dumps)."""
    if not raw:
        return []
    raw = raw.replace("><", "|").strip("<>|")
    return [t for t in raw.split("|") if t]


def parse_posts(path: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    questions, answers = [], []
    for _, elem in ET.iterparse(path, events=("end",)):
        if elem.tag != "row":
            continue
        a = elem.attrib
        kind = a.get("PostTypeId")
        if kind == QUESTION:
            questions.append(
                {
                    "id": int(a["Id"]),
                    "created": a["CreationDate"],
                    "title": a.get("Title", ""),
                    "body": a.get("Body", ""),
                    "tags": parse_tags(a.get("Tags")),
                    "owner_id": a.get("OwnerUserId"),
                }
            )
        elif kind == ANSWER:
            answers.append(
                {
                    "id": int(a["Id"]),
                    "parent_id": int(a["ParentId"]),
                    "created": a["CreationDate"],
                    "owner_id": a.get("OwnerUserId"),
                }
            )
        elem.clear()

    q = pd.DataFrame(questions)
    ans = pd.DataFrame(answers)
    for df in (q, ans):
        df["created"] = pd.to_datetime(df["created"])
        df["owner_id"] = pd.to_numeric(df["owner_id"], errors="coerce").astype("Int64")
    return q, ans


INITIAL_TITLE, INITIAL_BODY, INITIAL_TAGS = "1", "2", "3"


def parse_initial_revisions(path: Path, question_ids: set[int]) -> pd.DataFrame:
    """The title, body (Markdown) and tags exactly as the asker first posted them.

    Posts.xml has the LATEST version after any edits; edits can happen after answers arrive,
    so the first revision is the honest "known at posting time" text.
    """
    kinds = {INITIAL_TITLE: "title0", INITIAL_BODY: "body0", INITIAL_TAGS: "tags0"}
    rows: dict[int, dict] = {}
    for _, elem in ET.iterparse(path, events=("end",)):
        if elem.tag != "row":
            continue
        a = elem.attrib
        kind = kinds.get(a.get("PostHistoryTypeId"))
        if kind:
            post_id = int(a["PostId"])
            if post_id in question_ids:  # keep the first one if a post somehow has two
                rows.setdefault(post_id, {"id": post_id}).setdefault(kind, a.get("Text", ""))
        elem.clear()
    df = pd.DataFrame(list(rows.values()), columns=["id", "title0", "body0", "tags0"])
    df["tags0"] = df["tags0"].apply(lambda t: parse_tags(t) if isinstance(t, str) else None)
    return df


def use_original_text(questions: pd.DataFrame, initial: pd.DataFrame) -> pd.DataFrame:
    """Replace title, body and tags with the first revision where we have one.

    The Markdown body is rendered to HTML so the same cleaning code works for every body.
    If a question has no initial revision (rare), its current version is kept.
    """
    q = questions.merge(initial, on="id", how="left")
    has_title = q["title0"].fillna("").str.strip() != ""
    has_body = q["body0"].fillna("").str.strip() != ""
    has_tags = q["tags0"].apply(lambda t: isinstance(t, list) and len(t) > 0)
    q["title_edited"] = (has_title & (q["title0"] != q["title"])).astype(int)
    q["tags_edited"] = (has_tags & (q["tags0"].apply(_as_tuple) != q["tags"].apply(_as_tuple)))
    q["tags_edited"] = q["tags_edited"].astype(int)
    q["original_text"] = (has_title & has_body & has_tags).astype(int)

    q.loc[has_title, "title"] = q.loc[has_title, "title0"]
    q.loc[has_body, "body"] = q.loc[has_body, "body0"].apply(render_markdown)
    q.loc[has_tags, "tags"] = q.loc[has_tags, "tags0"]
    return q.drop(columns=["title0", "body0", "tags0"])


def _as_tuple(tags) -> tuple:
    return tuple(tags) if isinstance(tags, list | tuple) else ()


def parse_users(path: Path) -> pd.DataFrame:
    """Only the account creation date. Current reputation is NOT kept (it comes from the future)."""
    users = []
    for _, elem in ET.iterparse(path, events=("end",)):
        if elem.tag == "row":
            users.append({"id": int(elem.attrib["Id"]), "created": elem.attrib["CreationDate"]})
        elem.clear()
    df = pd.DataFrame(users)
    df["created"] = pd.to_datetime(df["created"])
    return df
