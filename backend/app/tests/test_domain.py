import random
from decimal import Decimal

import pytest

from app.domain import (
    COMPLETED,
    ExpenseRecord,
    SettlementRecord,
    allocate,
    compute_balances,
    convert,
    simplify_debts,
    split_equal,
)

INVALID_POSITIVE_AMOUNTS = [
    Decimal("0"),
    Decimal("0.00"),
    Decimal("-0.01"),
    Decimal("-100.00"),
    Decimal("0.001"),
    Decimal("10.005"),
]


def t3_expenses() -> list[ExpenseRecord]:
    return [
        ExpenseRecord(
            paid_by=1,
            amount_dzd=Decimal("5000.00"),
            shares=split_equal(Decimal("5000.00"), [1, 2, 3]),
        ),
        ExpenseRecord(
            paid_by=2,
            amount_dzd=Decimal("3000.00"),
            shares=split_equal(Decimal("3000.00"), [1, 2, 3]),
        ),
    ]


def random_amount(rng: random.Random, max_centimes: int = 500_000) -> Decimal:
    return Decimal(rng.randint(1, max_centimes)) * Decimal("0.01")


# --- SPEC §10 required tests -------------------------------------------------


def test_t1_split_equal_100_among_3_users() -> None:
    assert split_equal(Decimal("100.00"), [1, 2, 3]) == {
        1: Decimal("33.34"),
        2: Decimal("33.33"),
        3: Decimal("33.33"),
    }


def test_t2_split_equal_002_among_3_users() -> None:
    assert split_equal(Decimal("0.02"), [1, 2, 3]) == {
        1: Decimal("0.01"),
        2: Decimal("0.01"),
        3: Decimal("0.00"),
    }


def test_t3_balances_and_suggested_transfers() -> None:
    balances = compute_balances(t3_expenses())

    assert balances == {
        1: Decimal("2333.33"),
        2: Decimal("333.33"),
        3: Decimal("-2666.66"),
    }
    assert simplify_debts(balances) == [
        (3, 1, Decimal("2333.33")),
        (3, 2, Decimal("333.33")),
    ]


def test_t4_simplify_debts_greedy() -> None:
    balances = {1: Decimal("-1000.00"), 2: Decimal("600.00"), 3: Decimal("400.00")}

    assert simplify_debts(balances) == [
        (1, 2, Decimal("600.00")),
        (1, 3, Decimal("400.00")),
    ]


def test_t5_two_expenses_offset_to_one_transfer() -> None:
    expenses = [
        ExpenseRecord(
            paid_by=2,
            amount_dzd=Decimal("500.00"),
            shares={1: Decimal("500.00")},
        ),
        ExpenseRecord(
            paid_by=3,
            amount_dzd=Decimal("500.00"),
            shares={2: Decimal("500.00")},
        ),
    ]

    balances = compute_balances(expenses)

    assert balances == {1: Decimal("-500.00"), 2: Decimal("0.00"), 3: Decimal("500.00")}
    assert simplify_debts(balances) == [(1, 3, Decimal("500.00"))]


def test_t6_equal_eur_expense_uses_split_equal_on_dzd_total() -> None:
    amount = Decimal("100.00")
    amount_dzd = convert(amount, Decimal("150.25"))

    assert amount_dzd == Decimal("15025.00")
    assert split_equal(amount, [1, 2, 3]) == {
        1: Decimal("33.34"),
        2: Decimal("33.33"),
        3: Decimal("33.33"),
    }
    assert split_equal(amount_dzd, [1, 2, 3]) == {
        1: Decimal("5008.34"),
        2: Decimal("5008.33"),
        3: Decimal("5008.33"),
    }


def test_t7_custom_eur_expense_uses_allocate_on_dzd_total() -> None:
    amount = Decimal("10.00")
    shares_original = {1: Decimal("3.33"), 2: Decimal("3.33"), 3: Decimal("3.34")}
    amount_dzd = convert(amount, Decimal("150.1234"))

    assert amount_dzd == Decimal("1501.23")
    assert sum(shares_original.values(), Decimal("0.00")) == amount
    assert allocate(amount_dzd, shares_original) == {
        1: Decimal("499.91"),
        2: Decimal("499.91"),
        3: Decimal("501.41"),
    }


def test_t8_pending_settlement_changes_nothing_and_completed_settlement_counts() -> None:
    expenses = t3_expenses()
    balances_after_t3 = compute_balances(expenses)
    pending = SettlementRecord(
        from_user_id=3, to_user_id=1, amount=Decimal("2333.33"), status="PENDING"
    )
    cancelled = SettlementRecord(
        from_user_id=3, to_user_id=1, amount=Decimal("2333.33"), status="CANCELLED"
    )
    completed = SettlementRecord(
        from_user_id=3, to_user_id=1, amount=Decimal("2333.33"), status=COMPLETED
    )

    assert compute_balances(expenses, [pending]) == balances_after_t3
    assert compute_balances(expenses, [cancelled]) == balances_after_t3
    assert compute_balances(expenses, [completed]) == {
        1: Decimal("0.00"),
        2: Decimal("333.33"),
        3: Decimal("-333.33"),
    }


def test_t9_greedy_simplification_is_not_always_minimal() -> None:
    balances = {
        1: Decimal("4.00"),
        2: Decimal("3.00"),
        3: Decimal("-3.00"),
        4: Decimal("-2.00"),
        5: Decimal("-2.00"),
    }

    assert simplify_debts(balances) == [
        (3, 1, Decimal("3.00")),
        (4, 2, Decimal("2.00")),
        (5, 1, Decimal("1.00")),
        (5, 2, Decimal("1.00")),
    ]


# --- Splitting details and input validation ----------------------------------


def test_split_equal_ignores_input_order_and_gives_extra_centimes_to_lowest_ids() -> None:
    assert split_equal(Decimal("0.02"), [3, 1, 2]) == {
        1: Decimal("0.01"),
        2: Decimal("0.01"),
        3: Decimal("0.00"),
    }


@pytest.mark.parametrize("bad_amount", INVALID_POSITIVE_AMOUNTS)
def test_split_equal_rejects_invalid_total(bad_amount: Decimal) -> None:
    with pytest.raises(ValueError):
        split_equal(bad_amount, [1, 2, 3])


def test_split_equal_rejects_no_users_or_duplicate_users() -> None:
    with pytest.raises(ValueError):
        split_equal(Decimal("1.00"), [])
    with pytest.raises(ValueError):
        split_equal(Decimal("1.00"), [1, 1])


def test_allocate_breaks_remainder_ties_by_lowest_user_id() -> None:
    result = allocate(
        Decimal("0.02"),
        {1: Decimal("1.00"), 2: Decimal("1.00"), 3: Decimal("1.00")},
    )

    assert result == {1: Decimal("0.01"), 2: Decimal("0.01"), 3: Decimal("0.00")}


@pytest.mark.parametrize("bad_amount", INVALID_POSITIVE_AMOUNTS)
def test_allocate_rejects_invalid_total(bad_amount: Decimal) -> None:
    with pytest.raises(ValueError):
        allocate(bad_amount, {1: Decimal("1.00")})


def test_allocate_rejects_empty_negative_or_zero_sum_weights() -> None:
    with pytest.raises(ValueError):
        allocate(Decimal("10.00"), {})
    with pytest.raises(ValueError):
        allocate(Decimal("10.00"), {1: Decimal("-1.00"), 2: Decimal("2.00")})
    with pytest.raises(ValueError):
        allocate(Decimal("10.00"), {1: Decimal("0.00"), 2: Decimal("0.00")})


# --- Currency conversion -----------------------------------------------------


@pytest.mark.parametrize("bad_amount", INVALID_POSITIVE_AMOUNTS)
def test_convert_rejects_invalid_amount(bad_amount: Decimal) -> None:
    with pytest.raises(ValueError):
        convert(bad_amount, Decimal("150.25"))


@pytest.mark.parametrize("bad_rate", [Decimal("0"), Decimal("0.0000"), Decimal("-150.25")])
def test_convert_rejects_non_positive_rate(bad_rate: Decimal) -> None:
    with pytest.raises(ValueError):
        convert(Decimal("10.00"), bad_rate)


def test_convert_rounds_half_up_to_the_centime() -> None:
    # 0.01 * 0.5 = 0.005 exactly: ROUND_HALF_UP gives 0.01 (ROUND_HALF_EVEN would give 0.00).
    assert convert(Decimal("0.01"), Decimal("0.5")) == Decimal("0.01")


# --- Balance and simplification guards --------------------------------------


def test_compute_balances_rejects_shares_that_do_not_sum_to_amount() -> None:
    expense = ExpenseRecord(
        paid_by=1,
        amount_dzd=Decimal("10.00"),
        shares={1: Decimal("4.99"), 2: Decimal("5.00")},
    )

    with pytest.raises(ValueError):
        compute_balances([expense])


def test_compute_balances_rejects_settlement_to_self() -> None:
    expense = ExpenseRecord(
        paid_by=1,
        amount_dzd=Decimal("10.00"),
        shares={1: Decimal("10.00")},
    )
    settlement = SettlementRecord(
        from_user_id=1, to_user_id=1, amount=Decimal("1.00"), status=COMPLETED
    )

    with pytest.raises(ValueError):
        compute_balances([expense], [settlement])


def test_simplify_debts_rejects_balances_that_do_not_sum_to_zero() -> None:
    with pytest.raises(ValueError):
        simplify_debts({1: Decimal("1.00"), 2: Decimal("-0.99")})


def test_simplify_debts_handles_empty_and_all_zero_balances() -> None:
    assert simplify_debts({}) == []
    assert simplify_debts({1: Decimal("0.00"), 2: Decimal("0.00")}) == []


def test_simplify_debts_works_on_a_copy() -> None:
    balances = {1: Decimal("5.00"), 2: Decimal("-5.00")}

    transfers = simplify_debts(balances)

    assert transfers == [(2, 1, Decimal("5.00"))]
    assert balances == {1: Decimal("5.00"), 2: Decimal("-5.00")}


# --- Property test (fixed seed) ---------------------------------------------


def test_property_splits_balances_and_transfers_with_fixed_seed() -> None:
    rng = random.Random(20261229)

    for _ in range(100):
        user_count = rng.randint(1, 7)
        user_ids = list(range(1, user_count + 1))

        # split_equal: shares sum exactly to the total, and stay within one centime.
        total = random_amount(rng)
        participants = rng.sample(user_ids, k=rng.randint(1, user_count))
        equal_shares = split_equal(total, participants)
        assert set(equal_shares) == set(participants)
        assert sum(equal_shares.values(), Decimal("0.00")) == total
        assert all(share >= 0 for share in equal_shares.values())
        ordered_shares = [equal_shares[user_id] for user_id in sorted(participants)]
        assert max(ordered_shares) - min(ordered_shares) <= Decimal("0.01")

        # allocate: shares sum exactly to the total.
        weights = {user_id: random_amount(rng, max_centimes=100_000) for user_id in user_ids}
        allocated = allocate(total, weights)
        assert set(allocated) == set(user_ids)
        assert sum(allocated.values(), Decimal("0.00")) == total
        assert all(share >= 0 for share in allocated.values())

        # Random expenses (equal and custom) plus settlements: balances sum to zero.
        expenses: list[ExpenseRecord] = []
        for _ in range(rng.randint(0, 6)):
            amount = random_amount(rng)
            chosen = rng.sample(user_ids, k=rng.randint(1, user_count))
            if rng.randint(0, 1) == 0:
                shares = split_equal(amount, chosen)
            else:
                weights_for_expense = {
                    user_id: random_amount(rng, max_centimes=10_000) for user_id in chosen
                }
                shares = allocate(amount, weights_for_expense)
            expenses.append(
                ExpenseRecord(
                    paid_by=rng.choice(user_ids),
                    amount_dzd=amount,
                    shares=shares,
                )
            )

        settlements: list[SettlementRecord] = []
        if user_count >= 2:
            for _ in range(rng.randint(0, 4)):
                sender, receiver = rng.sample(user_ids, k=2)
                settlements.append(
                    SettlementRecord(
                        from_user_id=sender,
                        to_user_id=receiver,
                        amount=random_amount(rng),
                        status=rng.choice(["PENDING", "COMPLETED", "CANCELLED"]),
                    )
                )

        balances = compute_balances(expenses, settlements)
        assert sum(balances.values(), Decimal("0.00")) == Decimal("0.00")

        # Greedy transfers zero everyone, never exceed n-1 transfers, leave input intact.
        snapshot = dict(balances)
        transfers = simplify_debts(balances)
        assert balances == snapshot
        assert len(transfers) <= max(len(balances) - 1, 0)

        settled = dict(balances)
        for debtor, creditor, transfer_amount in transfers:
            assert debtor != creditor
            assert transfer_amount > 0
            settled[debtor] += transfer_amount
            settled[creditor] -= transfer_amount
        assert all(balance == Decimal("0.00") for balance in settled.values())
