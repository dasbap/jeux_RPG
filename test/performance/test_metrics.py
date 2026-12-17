import pytest

from scripts.performance_metrics import nearest_rank


@pytest.mark.parametrize(
    ("count", "percentile", "expected"),
    [
        (100, 50, 50),
        (100, 95, 95),
        (100, 99, 99),
        (50, 95, 48),
        (10, 95, 10),
        (10, 99, 10),
        (1, 99, 1),
    ],
)
def test_nearest_rank_uses_one_based_rank(count, percentile, expected):
    assert nearest_rank(list(range(1, count + 1)), percentile) == expected


def test_nearest_rank_sorts_values_before_selecting_rank():
    assert nearest_rank([9, 1, 5, 3], 50) == 3


@pytest.mark.parametrize("values, percentile", [([], 95), ([1], 0), ([1], 100.1)])
def test_nearest_rank_rejects_invalid_samples(values, percentile):
    with pytest.raises(ValueError):
        nearest_rank(values, percentile)
