import math
from collections.abc import Sequence


def nearest_rank(values: Sequence[float], percentile: float) -> float:
    if not values:
        raise ValueError("Un percentile nécessite au moins une mesure")
    if not 0 < percentile <= 100:
        raise ValueError("Le percentile doit être dans ]0, 100]")
    ordered = sorted(values)
    rank = math.ceil(len(ordered) * percentile / 100)
    return ordered[rank - 1]
