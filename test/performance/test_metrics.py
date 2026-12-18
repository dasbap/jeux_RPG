import math

import pytest

from scripts.performance_metrics import (
    environment_metadata,
    nearest_rank,
    outcome_counts,
    summarize_samples,
)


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


def test_summary_handles_empty_samples_without_fabricating_values():
    result = summarize_samples([])

    assert result["sample_count"] == 0
    assert all(result[key] is None for key in ("p50", "p95", "p99", "mean", "max"))


def test_summary_reports_dispersion_for_small_samples():
    result = summarize_samples([1, 3])

    assert result["sample_count"] == 2
    assert result["p50"] == 1
    assert result["p95"] == 3
    assert result["p99"] == 3
    assert result["population_stddev"] == 1
    assert result["population_variance"] == 1


def test_summary_handles_extreme_finite_values():
    result = summarize_samples([0, 1e-300, 1e150])

    assert result["min"] == 0
    assert result["max"] == 1e150
    assert result["p99"] == 1e150


@pytest.mark.parametrize("values", [[math.nan], [math.inf], [-1], [True]])
def test_summary_rejects_non_finite_negative_and_boolean_samples(values):
    with pytest.raises(ValueError):
        summarize_samples(values)


def test_outcome_counts_include_timeouts_and_incomplete_requests_as_failures():
    result = outcome_counts(8, 5, 3, incomplete=1, timeouts=1)

    assert result == {
        "attempts": 8,
        "successful": 5,
        "failed": 3,
        "incomplete": 1,
        "timeouts": 1,
        "failure_rate": 3 / 8,
    }


def test_outcome_counts_support_zero_attempts_without_division_errors():
    assert outcome_counts(0, 0, 0)["failure_rate"] == 0


def test_outcome_counts_reject_unclassified_attempts():
    with pytest.raises(ValueError, match="Chaque tentative"):
        outcome_counts(4, 3, 0)


def test_outcome_counts_reject_failure_subcounts_larger_than_failures():
    with pytest.raises(ValueError, match="doivent être des échecs"):
        outcome_counts(4, 2, 2, incomplete=2, timeouts=1)


def test_environment_metadata_contains_reproduction_context():
    result = environment_metadata("smoke", {"users": 10, "seed": 42}, 50)

    assert result["schema_version"] == 1
    assert result["scenario"] == {
        "id": "smoke",
        "parameters": {"users": 10, "seed": 42},
    }
    assert result["sample_count"] == 50
    assert result["environment"]["python_version"]
    assert result["environment"]["system"]
    assert result["percentile_method"].startswith("nearest-rank")
