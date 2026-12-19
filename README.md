# LeftOpen: Predicting Which Technical Questions Go Unanswered

Work in progress. LeftOpen looks at a question the moment it is posted on a technical Q&A site and predicts how likely it is to stay unanswered for 24 hours, so helpers can look at the risky ones first.

Data: [Database Administrators Stack Exchange](https://dba.stackexchange.com) data dump (2026-06-30), licensed under CC BY-SA.

## Run locally

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   |   macOS/Linux: source .venv/bin/activate
make install
make test
docker compose up db
```
