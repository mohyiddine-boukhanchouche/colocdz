# ColocDZ v1: technical specification

## 0. Scope
**In v1:** register/login, groups, members, expenses (equal and custom split),
DZD/EUR/USD, balances, suggested repayments, recorded repayments, React UI, tests, CI, seed.
**Not in v1:** deployment, UML, ADR, sprint reports, i18n, e2e tests, password reset,
email, file upload, notifications, editing an expense (delete and re-create).

## 1. Configuration (`.env`, with `.env.example` committed)
`DATABASE_URL`, `TEST_DATABASE_URL`, `JWT_SECRET`, `JWT_EXPIRE_MINUTES=60`,
`CORS_ORIGINS=http://localhost:5173`,
`FRANKFURTER_BASE_URL=https://api.frankfurter.dev/v2`, `FX_PROVIDERS=` (empty = blended),
`FX_TIMEOUT_SECONDS=5`. Frontend: `VITE_API_URL=http://localhost:8000`.
Engine uses `pool_pre_ping=True`. `docker-compose.yml` has a service `db` with a healthcheck
that creates both databases, `colocdz` and `colocdz_test`.

## 2. Database
All ids are integer PKs. Timestamps are `timestamptz`. All FKs declared and indexed.

| Table | Columns | Constraints |
|---|---|---|
| users | username, email, hashed_password, created_at | email unique (stored lowercase), username unique |
| groups | name(100), description(500), created_by→users, created_at | |
| group_members | group_id, user_id, joined_at, left_at NULL | unique(group_id, user_id) |
| expenses | group_id, paid_by→users, created_by→users, description(200), amount N(12,2), currency(3), exchange_rate N(18,8), amount_dzd N(18,2), split_type, expense_date, created_at | amount>0, amount_dzd>0, rate>0, currency in (DZD,EUR,USD) |
| expense_shares | expense_id (ON DELETE CASCADE), user_id, share_original N(12,2), share_dzd N(18,2) | both >=0, unique(expense_id,user_id) |
| exchange_rates | base_currency, target_currency, rate_date, source_date, rate N(18,8), fetched_at | unique(base,target,rate_date), rate>0 |
| settlements | group_id, from_user_id, to_user_id, amount N(18,2), status, created_at, settled_at NULL | amount>0, from<>to, status in (PENDING,COMPLETED,CANCELLED) |

The group **owner** is `groups.created_by`; the owner is added to `group_members` on creation.
Lists use `selectinload` to avoid N+1 queries.

## 3. Domain rules (`app/domain/`, pure functions)

### 3.1 Equal split
```
split_equal(total: Decimal, user_ids) -> {user_id: Decimal}
  ids = sorted(user_ids); q, r = divmod(centimes(total), len(ids))
  the first r ids get q+1 centimes, the others get q
```
### 3.2 Proportional allocation (largest remainder)
```
allocate(total: Decimal, weights: {user_id: Decimal})
  S = sum of weights in centimes
  for each user: base, rem = divmod(centimes(total) * weight_centimes, S)
  give the leftover centimes one each to the largest rem (tie: lowest user_id)
```
### 3.3 Currency
```
amount_dzd = (amount * rate).quantize(Decimal("0.01"), ROUND_HALF_UP)      # rate = 1 for DZD
equal:  share_original = split_equal(amount, ids)
        share_dzd      = split_equal(amount_dzd, ids)      # NOT a conversion of share_original
custom: share_original = client input (sum must equal amount exactly)
        share_dzd      = allocate(amount_dzd, share_original)
```
Balances use `share_dzd` only. The stored rate is never recalculated.

### 3.4 Balance
```
balance(u) = paid_dzd(u) - owed_dzd(u) + sent_completed(u) - received_completed(u)
```
Positive: u should receive. Negative: u should pay.
Only `COMPLETED` settlements count. PENDING and CANCELLED count for nothing.

### 3.5 Debt simplification (greedy)
```
repeat until every balance is 0:
  debtor   = most negative balance (tie: lowest user_id)
  creditor = largest positive balance (tie: lowest user_id)
  x = min(-balance[debtor], balance[creditor])
  emit (debtor -> creditor, x); balance[debtor] += x; balance[creditor] -= x
```
Work on a copy. Raise `ValueError` if the input does not sum to zero.
At most n-1 transfers. It is **not** guaranteed to be the minimum; never claim it is.

## 4. Authorization
| Action | Who |
|---|---|
| view group, expenses, balances, settlements | active member |
| add expense (any active member may be the payer) | active member |
| delete expense | its `created_by`, or group owner |
| add / remove member | group owner |
| create settlement | `from_user` or `to_user` |
| confirm settlement | `to_user` only (the receiver) |
| cancel settlement | `from_user` or `to_user` |

No/invalid/expired token → 401. Object does not exist → 404. Exists but not allowed → 403.

## 5. API
| Method and path | Success | Notes |
|---|---|---|
| POST /auth/register | 201 | username 3-30, email, password 8-128. Duplicate → 409 |
| POST /auth/login | 200 | OAuth2 form, `username` = email. Returns bearer token. Same 401 message for unknown email and wrong password |
| GET /users/me | 200 | |
| POST /groups, GET /groups, GET /groups/{id} | 201/200 | GET /groups returns only my groups; detail includes members |
| POST /groups/{id}/members | 201 | `{email}`. Unknown → 404, already active → 409, former member → reactivate |
| DELETE /groups/{id}/members/{user_id} | 204 | 409 if owner, balance ≠ 0, or has a PENDING settlement |
| POST /groups/{id}/expenses, GET same | 201/200 | newest first |
| GET /expenses/{id}, DELETE /expenses/{id} | 200/204 | delete → 409 if payer or a participant has left the group |
| GET /groups/{id}/balances | 200 | active members, `{user_id, username, balance}` |
| GET /groups/{id}/settlements/suggested | 200 | computed, never stored |
| GET /groups/{id}/settlements | 200 | recorded ones with status, newest first |
| POST /settlements | 201 | `{group_id, from_user_id, to_user_id, amount}` → PENDING; `from_user_id`/`to_user_id` must be active members (otherwise 422) |
| POST /settlements/{id}/confirm, /cancel | 200 | not PENDING → 409 |
| GET /currencies/rates?base=EUR&date= | 200 | authenticated; `base` default `EUR`, `date` default today (`Africa/Algiers`), future `date` → 422 |
| GET /health | 200 | no auth |

Expense request:
```json
{"description": "Courses", "amount": "3000.00", "currency": "DZD", "paid_by": 1,
 "expense_date": "2026-12-29", "split_type": "custom",
 "participants": [{"user_id": 1, "amount": "500.00"},
                  {"user_id": 2, "amount": "1000.00"},
                  {"user_id": 3, "amount": "1500.00"}]}
```
Validation (422): amount > 0 with at most 2 decimals; at least 1 participant, no duplicates;
`equal` forbids participant amounts; `custom` requires each > 0 and an exact sum;
all ids are active members; date not in the future (today = `Africa/Algiers`, default today).
Money fields in request JSON must be strings (integers and floats are rejected).

Expense response (`ExpenseRead`):
```json
{"id": 1, "group_id": 1, "paid_by": 1, "created_by": 1, "description": "Courses",
 "amount": "100.00", "currency": "EUR", "exchange_rate": "150.25000000",
 "amount_dzd": "15025.00", "split_type": "equal", "expense_date": "2026-12-29",
 "created_at": "2026-12-29T12:00:00Z",
 "shares": [{"user_id": 1, "share_original": "33.34", "share_dzd": "5008.34"}]}
```

`GET /currencies/rates` query defaults: `base=EUR`, `date` = today in `Africa/Algiers`.
`base` is trimmed and uppercased and must be `DZD`, `EUR` or `USD` (otherwise 422);
a `date` after today in `Africa/Algiers` returns 422 before any cache lookup or external call.

Currency rate response (`CurrencyRateRead`):
```json
{"date": "2026-12-29", "base": "EUR", "quote": "DZD", "rate": "149.59310000",
 "rate_date": "2026-12-29", "source_date": "2026-12-29"}
```
Money amounts, shares, `exchange_rate` and `rate` are JSON strings;
`exchange_rate` and `rate` are 8-decimal strings, amounts/shares are 2-decimal strings.

**Settlement creation limit (409 if exceeded):**
`amount <= min(-balance[from] - pending_out[from], balance[to] - pending_in[to])`
(`pending_out` / `pending_in`: total of PENDING amounts that user is sending / receiving).
Confirmation only requires PENDING. A suggestion is never auto-completed.

**State machine:** PENDING → COMPLETED, PENDING → CANCELLED. Nothing else.

## 6. Concurrency
Creating or deleting an expense, removing a member, and creating, confirming or cancelling a
settlement must first lock the group row (`SELECT ... FOR UPDATE`), then read balances and
status, then write, then commit once. Re-read any row loaded before the lock with
`execution_options(populate_existing=True)`.
Fetch the exchange rate **before** taking the lock: never hold a lock during an HTTP call.

## 7. Frankfurter client
- `GET {base_url}/rate/{BASE}/DZD?date=YYYY-MM-DD` (plus `providers=` if configured).
  Response: `{"date": "...", "base": "EUR", "quote": "DZD", "rate": 151.23}` (example values).
- **Never** use `api.frankfurter.app` or `/latest?from=&to=`: that is v1, which has no DZD.
- Parse with `response.json(parse_float=Decimal)`. Check base, quote and rate > 0.
- Cache first: look up (base, "DZD", expense_date). DZD → rate 1, no call.
  Insert with `ON CONFLICT DO NOTHING`. Store the response date in `source_date`.
- Timeout from config. Any timeout, non-200 or malformed body → 503
  `"Exchange rate unavailable, try again or enter the amount in DZD"`. Never guess a rate.

## 8. Auth details
Argon2 via `PasswordHash.recommended()`. JWT HS256; `sub` is the user id **as a string**;
`exp` uses timezone-aware UTC; decode with `algorithms=["HS256"]`.
Logout = the frontend deletes the token.

## 9. Frontend
Pages: Login, Register, Dashboard (my groups, create group), Group (members, expenses,
add-expense form with equal/custom and currency, delete), Balances tab (balances, suggested
repayments with "Record", recorded ones with Confirm/Cancel shown only to allowed users).
- One API wrapper: adds the token, logs out on 401, shows `detail`
  (a string, or an array on 422).
- Every page has loading, empty and error states. If a request takes > 4 s, show
  "Server is waking up…". No blank screens.
- Custom split form shows the remaining amount, computed in integer centimes parsed from
  the string; submit disabled until it is 0.
- Responsive from 360 px wide. UI language: French.

## 10. Required tests (exact expected values; users 1, 2, 3)
| # | Input | Expected |
|---|---|---|
| T1 | split_equal 100.00, 3 users | 33.34, 33.33, 33.33 |
| T2 | split_equal 0.02, 3 users | 0.01, 0.01, 0.00 |
| T3 | 1 pays 5000.00, 2 pays 3000.00, each split equally among 3 | balances +2333.33, +333.33, -2666.66; transfers 3→1 2333.33, 3→2 333.33 |
| T4 | balances {1:-1000, 2:600, 3:400} | 1→2 600, 1→3 400 |
| T5 | 2 pays 500 for {1}; 3 pays 500 for {2} | one transfer 1→3 500.00 |
| T6 | 100.00 EUR, rate 150.25, equal | amount_dzd 15025.00; share_dzd 5008.34, 5008.33, 5008.33 |
| T7 | 10.00 EUR, rate 150.1234, custom 3.33/3.33/3.34 | amount_dzd 1501.23; share_dzd 499.91, 499.91, 501.41 |
| T8 | after T3, settlement 3→1 2333.33 | PENDING: balances unchanged. COMPLETED: 0.00, +333.33, -333.33 |
| T9 | balances {1:+4, 2:+3, 3:-3, 4:-2, 5:-2} | greedy: 3→1 3, 4→2 2, 5→1 1, 5→2 1 (4 transfers although 3 is possible) |

Also: property test with a fixed random seed (shares sum exactly, balances sum to 0,
applying the transfers zeroes everyone, at most n-1 transfers); zero/negative/3-decimal
amounts rejected; non-member gets 403 on every group route; participant from another group
rejected; only the receiver can confirm; double confirm → 409; API failure → 503 and nothing
saved; cached rate → client not called.

Integration tests use real PostgreSQL (`TEST_DATABASE_URL`), schema built with
`alembic upgrade head`, tables truncated between tests, Frankfurter client faked through a
dependency override. **No test touches the network.**

## 11. Seed and CI
`python -m app.seed` (safe to run twice, no network): users ahmed@demo.dz (owner),
mohamed@demo.dz, ali@demo.dz, password `Demo1234!`; one group; DZD expenses and one EUR
expense with a fixed rate; one PENDING settlement.

`.github/workflows/ci.yml` on push and pull_request: PostgreSQL service, ruff check, ruff
format check, ESLint, Prettier check, pytest, frontend build.
