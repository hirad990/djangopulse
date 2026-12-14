from djangopulse.features import FEATURE_COUNT, FEATURE_GROUPS


def test_feature_catalogue_contains_more_than_one_hundred_capabilities():
    assert FEATURE_COUNT > 100
    assert len(FEATURE_GROUPS) >= 7
