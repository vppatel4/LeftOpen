"""All project settings in one place, so every number is easy to find and change."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# folders
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
MODELS_DIR = ROOT / "models"
REPORTS_DIR = ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"

# data source: Database Administrators Stack Exchange, dump of 2026-06-30
SITE = "dba.stackexchange.com"
DUMP_DATE = "2026-06-30"
DUMP_URL = (
    "https://archive.org/download/stackexchange_20260630/"
    f"stackexchange_20260630/{SITE}.7z"
)

# label
ANSWER_WINDOW_HOURS = 24  # unanswered_24h = 1 if no answer within this many hours
DROP_LAST_DAYS = 7  # questions this close to the dump end have no known outcome yet

# time based split (oldest -> newest)
TRAIN_FRAC = 0.70
VAL_FRAC = 0.15
TEST_FRAC = 0.15

# features
TOP_N_TAGS = 50

# threshold costs
COST_FN = 5.0  # missing a question that stays unanswered
COST_FP = 1.0  # flagging a question that would have been answered anyway

# how many questions helpers can review per day, as a share of daily volume
REVIEW_FRAC = 0.10

RANDOM_STATE = 42
