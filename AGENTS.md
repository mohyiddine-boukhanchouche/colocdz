# ColocDZ: rules for the coding agent

ColocDZ is a small Tricount/Splitwise for Algerian users: groups, shared expenses,
balances, debt simplification, repayments. University project, graded on financial
accuracy, security, tests and clean architecture.

**Read `docs/SPEC.md` before writing any code. It is the source of truth.**
If SPEC.md is silent or contradicts itself, stop and ask. Do not invent behaviour.

## Stack (do not substitute)
- Backend: Python 3.12+, FastAPI, SQLAlchemy 2.0 (**sync**, `select()` style), Alembic,
  PostgreSQL via `psycopg` 3 (`postgresql+psycopg://`), Pydantic v2, pydantic-settings,
  PyJWT, `pwdlib[argon2]`, httpx, pytest, ruff.
- Frontend: React + Vite, **JavaScript** (`.jsx`), Tailwind CSS v4 (`@tailwindcss/vite`,
  `@import "tailwindcss";`), react-router, Zustand, ESLint + Prettier.
- Do NOT use: passlib, python-jose, SQLite, `session.query()`, Pydantic v1 syntax,
  `@app.on_event`, Create React App, TypeScript.
- Do not type version numbers from memory. Install with pip/npm, then pin what was installed.

## Architecture
```
backend/app/
  main.py  core/  models/  schemas/  repositories/  services/  clients/  api/routes/  tests/
  domain/      # PURE functions: no FastAPI, no SQLAlchemy, no network
```
- routes: HTTP only. No business rules, no queries.
- services: business rules, authorization, transaction boundary (`db.commit()` here only).
- repositories: queries only. May `flush()`, never `commit()`.
- domain: splitting, conversion, balances, debt simplification.
- clients: external HTTP (Frankfurter).

## Money (never break these)
1. `Decimal` or integer centimes only. No `float` anywhere in money code, tests included.
2. PostgreSQL `NUMERIC`. JSON carries money as **strings** (`"100.50"`).
3. Sum of shares equals the expense amount exactly, in both the original currency and DZD.
4. Sum of all balances in a group equals `0.00`.
5. Build Decimals from strings: `Decimal("0.01")`, never `Decimal(0.01)`.
6. Frontend: never do money arithmetic with JS floats.

## Security
- Every group, expense and settlement route checks authentication AND membership
  server-side. Loading an object by id is never enough.
- Also check that every user id in a request body belongs to that group.
- Never return or log password hashes or tokens. No secrets in git. `JWT_SECRET` has no default.
- ORM or bound parameters only. CORS from an explicit list, never `*`.

## How to work
- Do only the phase you were asked for. No extra features, no "improvements".
- Before coding: list the files you will create or change and your plan.
- Small steps. After each one run the checks and show the real output.
- Never weaken, skip or delete a test to make it pass. Fix the code, or explain why
  the test contradicts SPEC.md and ask.
- Never say something works unless you ran it. Say what you could not verify.
- Work on a `feat/<name>` branch. Small commits with clear messages. Never push to `main`.
- At the end of a phase, append to `docs/AUDIT_NOTES.md`: files touched, the path of one
  request (frontend → route → service → repository → DB), and 3 likely oral-exam questions
  with short answers.

## Checks (all must pass before a phase is done)
Run from the repository root, with the backend virtualenv active.
```
docker compose up -d --wait db
(cd backend && alembic upgrade head && ruff check . && ruff format --check . && pytest -q)
(cd frontend && npm run lint && npm run format:check && npm run build)
```
(Skip a line only if that part does not exist yet.)
