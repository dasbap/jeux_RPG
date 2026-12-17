import math
import platform
import statistics
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime


def _numeric_samples(values: Sequence[float]) -> list[float]:
    samples = list(values)
    if any(
        type(value) not in (int, float) or not math.isfinite(value) or value < 0
        for value in samples
    ):
        raise ValueError("Les mesures doivent être des nombres finis positifs ou nuls")
    return samples


def nearest_rank(values: Sequence[float], percentile: float) -> float:
    samples = _numeric_samples(values)
    if not samples:
        raise ValueError("Un percentile nécessite au moins une mesure")
    if (
        type(percentile) not in (int, float)
        or not math.isfinite(percentile)
        or not 0 < percentile <= 100
    ):
        raise ValueError("Le percentile doit être dans ]0, 100]")
    ordered = sorted(samples)
    rank = math.ceil(len(ordered) * percentile / 100)
    return ordered[rank - 1]


def summarize_samples(values: Sequence[float]) -> dict:
    samples = _numeric_samples(values)
    if not samples:
        return {
            "sample_count": 0,
            "p50": None,
            "p95": None,
            "p99": None,
            "mean": None,
            "median": None,
            "population_stddev": None,
            "population_variance": None,
            "min": None,
            "max": None,
        }
    return {
        "sample_count": len(samples),
        "p50": nearest_rank(samples, 50),
        "p95": nearest_rank(samples, 95),
        "p99": nearest_rank(samples, 99),
        "mean": statistics.fmean(samples),
        "median": statistics.median(samples),
        "population_stddev": statistics.pstdev(samples),
        "population_variance": statistics.pvariance(samples),
        "min": min(samples),
        "max": max(samples),
    }


def outcome_counts(
    attempts: int,
    successes: int,
    failures: int,
    incomplete: int = 0,
    timeouts: int = 0,
) -> dict:
    values = (attempts, successes, failures, incomplete, timeouts)
    if any(type(value) is not int or value < 0 for value in values):
        raise ValueError(
            "Les compteurs de requêtes doivent être des entiers positifs ou nuls"
        )
    if attempts != successes + failures:
        raise ValueError(
            "Chaque tentative doit être classée comme réussie ou échouée"
        )
    if incomplete > failures or timeouts > failures or incomplete + timeouts > failures:
        raise ValueError(
            "Les requêtes incomplètes et expirées doivent être des échecs"
        )
    return {
        "attempts": attempts,
        "successful": successes,
        "failed": failures,
        "incomplete": incomplete,
        "timeouts": timeouts,
        "failure_rate": failures / attempts if attempts else 0.0,
    }


def environment_metadata(
    scenario_id: str,
    parameters: Mapping,
    sample_count: int,
) -> dict:
    if not isinstance(scenario_id, str) or not scenario_id:
        raise ValueError("L'identifiant du scénario est obligatoire")
    if type(sample_count) is not int or sample_count < 0:
        raise ValueError(
            "Le nombre d'échantillons doit être un entier positif ou nul"
        )
    if not isinstance(parameters, Mapping):
        raise ValueError("Les paramètres du scénario doivent être un objet")
    return {
        "schema_version": 1,
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "environment": {
            "python_version": platform.python_version(),
            "python_implementation": platform.python_implementation(),
            "python_build": list(platform.python_build()),
            "system": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
            "processor": platform.processor(),
            "platform": platform.platform(),
            "cpu_count": __import__("os").cpu_count(),
        },
        "scenario": {"id": scenario_id, "parameters": dict(parameters)},
        "sample_count": sample_count,
        "percentile_method": "nearest-rank (one-based rank, ceil(n*p))",
    }
