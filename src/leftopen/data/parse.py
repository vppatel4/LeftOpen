"""Stream Posts.xml and Users.xml into small pandas tables.

The XML files have one <row .../> per post or user. iterparse reads them one row at a
time and we clear each row after reading it, so memory stays low even for big files.
Only columns known at posting time are kept (plus ids needed to join tables).
"""

import xml.etree.ElementTree as ET
from pathlib import Path

import pandas as pd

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
