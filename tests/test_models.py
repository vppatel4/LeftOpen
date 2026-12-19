from datetime import datetime

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score

from leftopen.features.serving import question_row
from leftopen.models.baselines import MajorityBaseline, RuleBaseline
from leftopen.models.explain import nice_name, top_reasons
from leftopen.models.pipelines import lr_structured

SERVING = {"top_tags": ["mysql"], "tag_stats": {"mysql": [500, 400]}}


def test_majority_baseline_pr_auc_equals_positive_rate():
    X = pd.DataFrame({"a": range(10)})
    y = np.array([1, 0, 0, 1, 0, 0, 0, 0, 0, 1])
    p = MajorityBaseline().fit(X, y).predict_proba(X)[:, 1]
    assert np.allclose(p, 0.3)
    assert average_precision_score(y, p) == 0.3


def test_rule_baseline_flags_long_or_rare():
    X = pd.DataFrame({"body_len": [100, 100, 5000, 100], "tag_count_min": [500, 3, 500, 500]})
    p = RuleBaseline().fit(X, None).predict_proba(X)[:, 1]
    assert p.tolist() == [0, 1, 1, 0]


def test_nice_names():
    assert nice_name("counts__body_len") == "body length"
    assert nice_name("text__index scan") == 'words: "index scan"'
    assert nice_name("tags__tag_mysql") == "tag: mysql"
    assert nice_name("time__hour_3") == "posted at hour 3 (UTC)"
    assert nice_name("time__day_of_week_5") == "posted on a Saturday"


def test_top_reasons_for_logistic_regression():
    rows = [
        question_row("t", "<pre>x</pre>" * (i % 2) + "body", ["mysql"], SERVING,
                     datetime(2024, 1, 1, i % 24))
        for i in range(60)
    ]
    X = pd.concat(rows, ignore_index=True)
    y = (X["n_code_blocks"] == 0).astype(int).to_numpy()
    model = lr_structured(["tag_mysql"], balanced=False).fit(X, y)
    reasons = top_reasons(model, X.iloc[:1], k=3)[0]
    assert 1 <= len(reasons) <= 3
    assert reasons[0]["feature"] == "number of code blocks"
    assert reasons[0]["direction"] == "raises risk"  # row 0 has no code block
