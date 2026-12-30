# 6. Architecture logicielle

## 6.1 Vue d'ensemble

ColocDZ est une application **web full-stack client-serveur** :

```
┌─────────────────┐   HTTPS/JSON + Bearer JWT   ┌──────────────────────────┐
│  React SPA      │ ──────────────────────────► │  FastAPI (backend/app)   │
│  (Vite, Tailwind│ ◄────────────────────────── │                          │
│   v4, JS)       │                             │   routes → services →    │
└─────────────────┘                             │   repositories → models  │
                                                └──────┬───────────┬───────┘
                                                       │           │ HTTP (httpx)
                                                       ▼           ▼
                                              ┌────────────┐  ┌──────────────────┐
                                              │ PostgreSQL │  │ Frankfurter API  │
                                              │ 16 (NUMERIC│  │ v2 /rate/{B}/DZD │
                                              │  + CHECK)  │  │ (taux externes)  │
                                              └────────────┘  └──────────────────┘
```

- **Backend** : API REST synchrone (FastAPI + SQLAlchemy 2.0 sync + psycopg 3),
  une session DB par requête, une transaction par opération métier.
- **Frontend** : SPA React 19 + Vite — **au stade actuel : page statique
  uniquement**, aucun appel API (voir §6.5).
- **Persistance** : PostgreSQL 16 via `docker-compose.yml` (port loopback
  `127.0.0.1:5433`, healthcheck créant `colocdz` et `colocdz_test`).
- **Service externe** : Frankfurter v2 (`api.frankfurter.dev`), timeout 5 s
  configurable, endpoint `/rate/{BASE}/DZD` — la v1 de l'API (sans DZD) est
  explicitement proscrite.

## 6.2 Architecture en couches (backend)

```
backend/app/
├── api/
│   ├── deps.py            # get_db, get_current_user (Bearer→User), get_frankfurter_client
│   └── routes/            # Couche HTTP : routing, auth, mapping exceptions→codes
│       ├── health.py      # GET /health (sans auth)
│       ├── auth.py        # POST /auth/register, /auth/login
│       ├── users.py       # GET /users/me
│       ├── groups.py      # groupes + membres
│       ├── expenses.py    # dépenses + devises (currencies inclus ici ? non : séparé)
│       ├── settlements.py # soldes, suggestions, règlements
│       └── currencies.py  # GET /currencies/rates
├── services/              # Couche métier : règles, autorisation, commit/rollback
│   ├── auth_service.py    # register/login/token, exceptions auth
│   ├── group_service.py   # groupes, membres, is_active_member (point unique)
│   ├── expense_service.py # création/listing/suppression de dépenses
│   ├── currency_service.py# résolution de taux (cache→HTTP), quantification
│   ├── balance_service.py # adaptateur DB → domaine (records → compute_balances)
│   └── settlement_service.py # soldes, suggestions, règlements, verrous
├── repositories/          # Couche données : requêtes select(), flush() jamais commit()
│   ├── user_repository.py
│   ├── group_repository.py# + get_for_update (SELECT ... FOR UPDATE)
│   ├── expense_repository.py
│   ├── rate_repository.py # + insert_if_absent (INSERT ... ON CONFLICT DO NOTHING)
│   └── settlement_repository.py
├── domain/                # Couche métier pure : AUCUN import FastAPI/SQLAlchemy/httpx
│   ├── money.py           # Decimal/centimes, validation, plafonds
│   ├── splits.py          # split_equal, allocate (largest remainder)
│   ├── currency.py        # convert (HALF_UP)
│   └── balances.py        # ExpenseRecord, SettlementRecord, compute_balances,
│                          # simplify_debts
├── models/                # Couche persistance : SQLAlchemy Declarative, 7 tables
├── schemas/               # Couche contrat : Pydantic v2, validation d'entrée
├── clients/
│   └── frankfurter.py     # FrankfurterClient : HTTP externe, parsing strict
├── core/
│   ├── config.py          # Settings (pydantic-settings, .env)
│   ├── database.py        # engine + SessionLocal + get_db
│   ├── security.py        # Argon2 + JWT
│   └── dates.py           # today_algiers (Africa/Algiers)
├── main.py                # create_app : CORS, handler 422, include_router ×7
└── tests/                 # pytest : domaine pur + API sur vraie PostgreSQL
```

### Responsabilités et règles de dépendance

| Couche | Responsabilité | Règle vérifiable |
|---|---|---|
| `api/routes` | HTTP uniquement : parse, auth, appel service, mapping exceptions→status | aucune règle métier, aucune requête DB directe |
| `api/deps` | Injection : session DB, utilisateur courant, client FX | `get_current_user` = Bearer→401→User |
| `services` | Règles métier, autorisation, **seule couche qui `commit()`** | `db.commit()` uniquement ici ; `rollback()` avant chaque exception métier |
| `repositories` | Requêtes SQLAlchemy `select()` style | `flush()` permis (récupérer ids), `commit()` interdit |
| `domain` | Calculs financiers purs | zéro import technique ; `Decimal`/centimes only |
| `models` | Schéma ORM + contraintes | reflète la migration Alembic |
| `schemas` | Validation d'entrée/sortie Pydantic v2 | montants = chaînes décimales ; `Id` borné 1..2³¹−1 |
| `clients` | HTTP externe | timeout, parsing `Decimal`, erreurs normalisées |
| `core` | Config, DB, sécu, dates | `JWT_SECRET` sans défaut ; CORS whitelist |

**DAG des dépendances** : routes → services → repositories/domain/clients ;
services → domain (via `balance_service` adaptateur) ; repositories → models ;
schemas → domain (`parse_money_string` → `validate_amount`) ; tout → core.
Aucun cycle. `domain` est la feuille la plus pure — testable sans base.

## 6.3 Communications

### 6.3.1 Frontend ↔ Backend (prévu, non implémenté)

SPEC §9 : SPA appelle l'API JSON avec `Authorization: Bearer <jwt>` ;
`VITE_API_URL` ; wrapper unique qui ajoute le token, déconnecte sur 401 et
affiche `detail` (string ou array 422). **État réel : aucun appel** — le
frontend est une page statique ; cette interaction est donc **spécifiée mais
non implémentée**.

### 6.3.2 Backend ↔ PostgreSQL

- `create_engine(DATABASE_URL, pool_pre_ping=True)` ; `SessionLocal`
  (`autoflush=False, expire_on_commit=False`) ; `get_db` = une session par
  requête, fermée en `finally`.
- Migrations Alembic (`alembic upgrade head`) — schéma versionné, la même
  migration construit la base de test.
- Verrou pessimiste : `group_repository.get_for_update` =
  `SELECT ... FOR UPDATE` sur la ligne `groups` — point de sérialisation de
  toutes les mutations concurrentes (dépense, membre, règlement).
- Relectures post-verrou avec `execution_options(populate_existing=True)`
  (`get_for_update`, `get_active_member`, `list_expenses_with_shares`,
  `settlement_repository.get_by_id/list_by_group`,
  `expense_repository.get_by_id_with_shares`) — contourne l'identity map
  SQLAlchemy pour voir l'état commité par une transaction concurrente.

### 6.3.3 Backend ↔ Frankfurter

- `FrankfurterClient.fetch_rate(base, "DZD", date)` :
  `GET {FRANKFURTER_BASE_URL}/rate/{BASE}/DZD?date=…[&providers=…]`,
  timeout `FX_TIMEOUT_SECONDS`.
- Réponse parsée avec `parse_float=Decimal, parse_int=Decimal` ; validations :
  `base`/`quote` attendus, date ISO, `rate` Decimal fini > 0 ; tout écart →
  `FrankfurterError` → `ExchangeRateUnavailableError` → **503**.
- Résolution en `currency_service.get_rate` : DZD→1 sans appel ; cache
  `(base, DZD, rate_date)` ; sinon HTTP ; taux quantifié 8 décimales
  `ROUND_HALF_UP` ; `insert_if_absent` (`ON CONFLICT DO NOTHING`) ; retourne
  le taux **quantifié** (identique au stocké).
- **Jamais d'appel HTTP pendant un verrou** : le taux est résolu avant
  `get_for_update` (SPEC §6).

### 6.3.4 Transactions

- Une transaction = une requête mutante ; `commit()` dans le service
  uniquement ; `rollback()` systématique avant de lever une exception métier.
- Conséquence : atomicité « dépense + parts + taux » ou « règlement + statut »
  en un seul commit.

## 6.4 Sécurité

| Mécanisme | Implémentation | Fichier |
|---|---|---|
| Hachage mot de passe | Argon2 via `pwdlib.PasswordHash.recommended()` | `core/security.py` |
| Jeton | JWT HS256, `sub`=id en string, `exp` UTC, `algorithms=["HS256"]` | `core/security.py` |
| Secret | `JWT_SECRET` sans défaut → échec de démarrage sans env | `core/config.py` |
| Auth par route | `get_current_user` : Bearer→decode→reload user→401 | `api/deps.py` |
| Autorisation | `require_active_member`, `require_group_owner`, contrôles par ressource | `group_service`, services |
| Anti-énumération | 401 identique + `_DUMMY_PASSWORD_HASH` (vérification Argon2 même si email inconnu) | `auth_service.py` |
| Injection SQL | ORM / `select()` uniquement, params liés ; `pg_insert` pour l'upsert | repositories |
| CORS | origines explicites validées (`*` et liste vide rejetés), `allow_credentials=False` | `config.py`, `main.py` |
| Fuite de secrets | `UserRead` exclut `hashed_password` ; handler 422 retire `input`/`ctx` ; tests vérifient `$argon2` absent des réponses | `schemas/user.py`, `main.py` |
| Base de test | `TEST_DATABASE_URL` doit finir par `_test` sinon RuntimeError | `tests/conftest.py` |
| Limites | **absentes** : pas de rate limiting (non spécifié) ; JWT non révocable (pas de logout serveur, pas de refresh) | — |

## 6.5 Écart architecture documentée vs implémentée

| Documenté (AGENTS.md/SPEC) | Réel |
|---|---|
| Frontend React complet (router, Zustand, pages, API wrapper) | Squelette statique (`App.jsx` seul), deps absentes de `package.json` |
| CI GitHub Actions | `.github/` inexistant |
| Seed `python -m app.seed` | module inexistant |
| Couches routes/services/repositories/domain | **Conforme** |
| Transactions : commit service uniquement | **Conforme** |
| Verrous FOR UPDATE + populate_existing | **Conforme** |
| Frankfurter v2 + cache ON CONFLICT | **Conforme** |

## 6.6 Modèle de déploiement (cible v1)

Monolithique local : `docker compose up db` (PostgreSQL 16 alpine, volume
`colocdz_pgdata`, port 5433 loopback) + `uvicorn app.main:app` (8000) +
`vite dev` (5173). Pas de conteneurisation applicative, pas d' orchestrateur,
pas de TLS — le déploiement est explicitement hors périmètre v1.
