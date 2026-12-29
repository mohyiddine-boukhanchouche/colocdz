from collections.abc import Iterable, Mapping
from decimal import Decimal

from app.domain.money import from_centimes, to_centimes


def split_equal(total: Decimal, user_ids: Iterable[int]) -> dict[int, Decimal]:
    """Split ``total`` equally, giving leftover centimes to the lowest user ids.

    Rounding happens once, on the total converted to integer centimes: divmod
    keeps the sum exact (no centime is created or lost), and giving the
    remainder to the sorted lowest ids makes the result deterministic and
    auditable instead of hiding a rounding bias.
    """
    total_centimes = to_centimes(total, name="total")
    ids = sorted(user_ids)
    if not ids:
        raise ValueError("at least one user id is required")
    if len(set(ids)) != len(ids):
        raise ValueError("user ids must be unique")

    base, remainder = divmod(total_centimes, len(ids))
    return {
        user_id: from_centimes(base + (1 if position < remainder else 0))
        for position, user_id in enumerate(ids)
    }


def allocate(total: Decimal, weights: Mapping[int, Decimal]) -> dict[int, Decimal]:
    """Allocate ``total`` proportionally to ``weights`` with largest remainders.

    Each user first receives the whole centimes of their exact proportional
    share; the centimes left over go one each to the largest remainders (ties by
    lowest user id). Integer centime arithmetic guarantees the shares add up to
    ``total`` exactly, while the largest-remainder rule keeps every share within
    one centime of its exact proportional value.
    """
    total_centimes = to_centimes(total, name="total")
    if not weights:
        raise ValueError("at least one weight is required")

    weight_centimes = {
        user_id: to_centimes(weight, allow_zero=True, name="weight")
        for user_id, weight in weights.items()
    }
    total_weight = sum(weight_centimes.values())
    if total_weight <= 0:
        raise ValueError("sum of weights must be positive")

    ids = sorted(weight_centimes)
    bases: dict[int, int] = {}
    remainders: dict[int, int] = {}
    for user_id in ids:
        base, remainder = divmod(total_centimes * weight_centimes[user_id], total_weight)
        bases[user_id] = base
        remainders[user_id] = remainder

    leftover = total_centimes - sum(bases.values())
    by_remainder = sorted(ids, key=lambda user_id: (-remainders[user_id], user_id))
    for user_id in by_remainder[:leftover]:
        bases[user_id] += 1

    return {user_id: from_centimes(bases[user_id]) for user_id in ids}
