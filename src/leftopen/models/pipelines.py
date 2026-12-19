"""scikit-learn pipelines for each model.

Each pipeline takes the raw feature DataFrame and does its own preprocessing, so the
exact same object is used for training, evaluation and the API.
"""

import numpy as np
from lightgbm import LGBMClassifier
from sklearn.compose import ColumnTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler

from leftopen import config

# counts are very skewed (most bodies are short, a few are huge), so we take log(1 + x) first
COUNT_COLS = [
    "title_len", "body_len", "n_code_blocks", "n_links", "n_images", "n_tags",
    "tag_count_min", "asker_prev_questions", "asker_prev_answers", "asker_account_age_days",
]
RATE_COLS = ["tag_rate_mean", "tag_rate_min", "title_ends_q"]
TIME_COLS = ["hour", "day_of_week"]  # one-hot: 3am is not "3 times" 1am


def _structured(tag_cols: list[str]) -> list:
    return [
        ("counts", Pipeline([
            ("log", FunctionTransformer(np.log1p, feature_names_out="one-to-one")),
            ("scale", StandardScaler()),
        ]), COUNT_COLS),
        ("rates", StandardScaler(), RATE_COLS),
        ("time", OneHotEncoder(handle_unknown="ignore"), TIME_COLS),
        ("tags", "passthrough", tag_cols),
    ]


def _tfidf() -> TfidfVectorizer:
    # words + 2-word phrases, capped vocabulary, ignore very rare terms
    return TfidfVectorizer(
        ngram_range=(1, 2), max_features=50_000, min_df=5, sublinear_tf=True,
        dtype=np.float32,
    )


def lr_structured(tag_cols, balanced: bool, C: float = 1.0) -> Pipeline:
    pre = ColumnTransformer(_structured(tag_cols))
    clf = LogisticRegression(
        C=C, max_iter=2000, class_weight="balanced" if balanced else None,
    )
    return Pipeline([("pre", pre), ("clf", clf)])


def lr_text(tag_cols, balanced: bool, C: float = 1.0) -> Pipeline:
    pre = ColumnTransformer(_structured(tag_cols) + [("text", _tfidf(), "text")])
    clf = LogisticRegression(
        C=C, max_iter=2000, solver="liblinear",
        class_weight="balanced" if balanced else None,
    )
    return Pipeline([("pre", pre), ("clf", clf)])


def lgbm(tag_cols, scale_pos_weight: float = 1.0, num_leaves: int = 31) -> Pipeline:
    pre = ColumnTransformer(_structured(tag_cols) + [("text", _tfidf(), "text")])
    clf = LGBMClassifier(
        n_estimators=400,
        learning_rate=0.05,
        num_leaves=num_leaves,
        min_child_samples=50,
        colsample_bytree=0.5,
        scale_pos_weight=scale_pos_weight,
        random_state=config.RANDOM_STATE,
        verbose=-1,
    )
    return Pipeline([("pre", pre), ("clf", clf)])
