"""XML -> parquet with labels.

Usage:
    python -m leftopen.data.build
"""

import json

from leftopen import config
from leftopen.data.labels import add_labels
from leftopen.data.parse import parse_posts, parse_users


def main() -> None:
    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    print("parsing Posts.xml ...")
    questions, answers = parse_posts(config.RAW_DIR / "Posts.xml")
    print(f"  {len(questions):,} questions, {len(answers):,} answers")

    print("parsing Users.xml ...")
    users = parse_users(config.RAW_DIR / "Users.xml")
    print(f"  {len(users):,} users")

    # the dump end is the newest timestamp we can see in the data
    dump_end = max(questions["created"].max(), answers["created"].max())
    labeled = add_labels(questions, answers, dump_end)
    print(f"  dump end {dump_end}, kept {len(labeled):,} labeled questions")

    labeled.to_parquet(config.PROCESSED_DIR / "questions.parquet", index=False)
    answers.to_parquet(config.PROCESSED_DIR / "answers.parquet", index=False)
    users.to_parquet(config.PROCESSED_DIR / "users.parquet", index=False)
    meta = {
        "dump_end": str(dump_end),
        "n_questions_parsed": len(questions),
        "n_answers_parsed": len(answers),
        "n_users": len(users),
    }
    (config.PROCESSED_DIR / "meta.json").write_text(json.dumps(meta, indent=2))
    print("saved to", config.PROCESSED_DIR)


if __name__ == "__main__":
    main()
