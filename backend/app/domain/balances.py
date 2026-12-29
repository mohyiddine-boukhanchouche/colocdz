from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from decimal import Decimal

from app.domain.money import ZERO, from_centimes, to_centimes, validate_money

COMPLETED = "COMPLETED"


@dataclass(frozen=True, slots=True)
class ExpenseRecord:
    """The DZD facts of one expense that matter for balances."""

    paid_by: int
    amount_dzd: Decimal
    shares: Mapping[int, Decimal]


@dataclass(frozen=True, slots=True)
class SettlementRecord:
    """One recorded repayment; only COMPLETED settlements affect balances."""

    from_user_id: int
    to_user_id: int
    amount: Decimal
    status: str = COMPLETED


def compute_balances(
    expenses: Iterable[ExpenseRecord],
    settlements: Iterable[SettlementRecord] = (),
) -> dict[int, Decimal]:
    """Compute each user's DZD balance: paid - owed + sent - received.

    Everything is computed in DZD only (``share_dzd``), so the original currency
    never leaks into balances. Every input share is validated and must add up to
    the expense's DZD amount exactly; otherwise a centime could be created or
    lost and the sum of all balances would not be zero. PENDING and CANCELLED
    settlements are deliberately ignored.
    """
    balances: dict[int, Decimal] = {}

    for expense in expenses:
        amount_centimes = to_centimes(expense.amount_dzd, name="amount_dzd")
        amount = from_centimes(amount_centimes)
        shares: dict[int, Decimal] = {}
        share_centimes_total = 0
        for user_id, share in expense.shares.items():
            share_centimes = to_centimes(share, allow_zero=True, name="share_dzd")
            share_centimes_total += share_centimes
            shares[user_id] = from_centimes(share_centimes)
        if share_centimes_total != amount_centimes:
            raise ValueError("expense shares must sum exactly to amount_dzd")

        balances[expense.paid_by] = balances.get(expense.paid_by, ZERO) + amount
        for user_id, share in shares.items():
            balances[user_id] = balances.get(user_id, ZERO) - share

    for settlement in settlements:
        if settlement.status != COMPLETED:
            continue
        if settlement.from_user_id == settlement.to_user_id:
            raise ValueError("a settlement cannot be from a user to themselves")
        amount = from_centimes(to_centimes(settlement.amount, name="amount"))
        balances[settlement.from_user_id] = balances.get(settlement.from_user_id, ZERO) + amount
        balances[settlement.to_user_id] = balances.get(settlement.to_user_id, ZERO) - amount

    return balances


def simplify_debts(balances: Mapping[int, Decimal]) -> list[tuple[int, int, Decimal]]:
    """Greedily match the largest debtor with the largest creditor.

    The input is copied and validated to sum to zero; the caller's mapping is
    never mutated. Each transfer uses integer centimes and clears at least one
    balance completely, so there are at most n-1 transfers. This greedy rule is
    deterministic (ties go to the lowest user id) and easy to audit, but it is
    not guaranteed to produce the minimum number of transfers.
    """
    work: dict[int, Decimal] = {}
    for user_id, balance in balances.items():
        validate_money(balance, name="balance")
        work[user_id] = from_centimes(int(balance * 100))

    if sum(work.values(), ZERO) != ZERO:
        raise ValueError("balances must sum to zero")

    transfers: list[tuple[int, int, Decimal]] = []
    while True:
        debtors = [user_id for user_id, balance in work.items() if balance < 0]
        if not debtors:
            break
        creditors = [user_id for user_id, balance in work.items() if balance > 0]
        debtor = min(debtors, key=lambda user_id: (work[user_id], user_id))
        creditor = min(creditors, key=lambda user_id: (-work[user_id], user_id))
        amount = min(-work[debtor], work[creditor])
        transfers.append((debtor, creditor, amount))
        work[debtor] += amount
        work[creditor] -= amount

    return transfers
