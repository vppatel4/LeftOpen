from leftopen import config


def test_split_fractions_add_up():
    total = config.TRAIN_FRAC + config.VAL_FRAC + config.TEST_FRAC
    assert abs(total - 1.0) < 1e-9


def test_costs_are_positive():
    assert config.COST_FN > 0
    assert config.COST_FP > 0


def test_review_fraction_is_a_share():
    assert 0 < config.REVIEW_FRAC <= 1
