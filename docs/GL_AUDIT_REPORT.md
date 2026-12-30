# GL Audit Report — ColocDZ

> Audit réalisé le 2026-12-30 sur le dépôt `mohyiddine-boukhanchouche/colocdz`
> (commit `1eb6fdb`, merge de `feat/phase-5-balances`).
> Statuts utilisés : **Spécifié** / **Implémenté** / **Testé** / **Partiel** /
> **Non implémenté** / **Inconnu**.

---

## 1. Résumé exécutif

ColocDZ est une application web de **partage de dépenses de colocation** inspirée de
Tricount/Splitwise, ciblant des utilisateurs algériens. Elle permet de créer des
groupes, d'enregistrer des dépenses en DZD/EUR/USD avec partage égal ou personnalisé,
de calculer les soldes en DZD, de suggérer des remboursements (simplification de
dettes gloutonne) et d'enregistrer des règlements avec un cycle de vie
`PENDING → COMPLETED | CANCELLED`.

Côté backend, le projet est **remarquablement complet et conforme à sa
spécification** : les 5 phases (domaine pur, schéma+migration, auth, groupes,
dépenses+devises, soldes+règlements) sont implémentées, testées sur un vrai
PostgreSQL, avec une attention forte à la précision monétaire (`Decimal`,
centimes entiers), à la concurrence (verrou `SELECT ... FOR UPDATE` sur la ligne
groupe) et à la sécurité (autorisation côté serveur à chaque route, 401/403/404/409
soignés).

Côté frontend, en revanche, **seul un squelette existe** : une page statique
« Application en construction ». Aucune page, aucun appel API, aucun routeur,
aucun store. La spec §9 (Login, Register, Dashboard, Group, Balances) n'est **pas
implémentée**.

Deux éléments de la spec §11 sont **absents du dépôt** : le script de seed
(`python -m app.seed`) et la CI GitHub Actions (`.github/workflows/ci.yml`).

---

## 2. Présentation de ColocDZ

- **Problème métier** : dans une colocation, les dépenses communes (courses,
  factures, loyer…) sont avancées par des personnes différentes ; sans outil,
  le suivi des dettes se fait sur papier ou tableur, sans conversion de devises
  fiable ni historique.
- **Solution** : un mini-Splitwise local : groupes de colocataires, dépenses
  multi-devises converties en DZD (devise de référence), soldes nets,
  suggestions de remboursement et règlements confirmés manuellement.
- **Objectifs produit** (SPEC §0) : v1 = register/login, groupes, membres,
  dépenses (equal/custom), DZD/EUR/USD, soldes, suggestions, règlements,
  UI React, tests, CI, seed.
- **Utilisateurs** : des colocataires (personnes physiques), chacun avec un
  compte ; le « propriétaire » du groupe (`groups.created_by`) a des droits
  d'administration.
- **Exclusions explicites v1** (SPEC §0) : déploiement, UML, ADR, rapports de
  sprint, i18n, tests e2e, réinitialisation de mot de passe, email, upload de
  fichiers, notifications, édition de dépense (delete + re-create).

---

## 3. Périmètre fonctionnel

### Implémenté et testé (backend complet)

| Domaine | État |
|---|---|
| Inscription / connexion JWT | Implémenté + testé |
| Groupes (création, liste, détail) | Implémenté + testé |
| Membres (ajout par email, retrait, réactivation) | Implémenté + testé |
| Dépenses (equal + custom, 3 devises) | Implémenté + testé |
| Conversion de devises + cache de taux | Implémenté + testé |
| Soldes par membre | Implémenté + testé |
| Suggestions de remboursement | Implémenté + testé |
| Règlements PENDING/COMPLETED/CANCELLED | Implémenté + testé |
| API `/currencies/rates` | Implémenté + testé |
| Health check | Implémenté + testé |

### Spécifié mais NON implémenté

| Élément | Référence |
|---|---|
| Toutes les pages frontend (Login, Register, Dashboard, Group, Balances) | SPEC §9 |
| Wrapper API unique, gestion token, états loading/empty/error | SPEC §9 |
| Formulaire de partage custom avec calcul centimes | SPEC §9 |
| Seed `python -m app.seed` | SPEC §11 — **aucun `app/seed.py` dans le dépôt** |
| CI `.github/workflows/ci.yml` | SPEC §11 — **aucun `.github/` dans le dépôt** |
| react-router, Zustand (dépendances SPEC/AGENTS) | absents de `frontend/package.json` |

---

## 4. Acteurs et rôles

| Acteur | Description | Droits |
|---|---|---|
| **Visiteur** | Non authentifié | `GET /health` uniquement ; toute autre route → 401 |
| **Utilisateur** | Compte enregistré | Créer des groupes, en être membre, créer/lire/supprimer (selon droits) dépenses et règlements |
| **Propriétaire de groupe** | `groups.created_by` | Tout ce que fait un membre + ajout/retrait de membres + suppression de dépenses |
| **Payeur** (`expenses.paid_by`) | Avance la dépense | Comptabilisé comme créditeur dans les soldes |
| **Créateur de dépense** (`expenses.created_by`) | Auteur de l'enregistrement | Peut supprimer sa dépense |
| **Expéditeur / Destinataire** (`settlements.from_user_id` / `to_user_id`) | Parties d'un règlement | Création : l'une ou l'autre ; annulation : l'une ou l'autre ; **confirmation : destinataire uniquement** |
| **Ancien membre** (`group_members.left_at` renseigné) | A quitté le groupe | Aucun accès ; ses parts historiques restent dans les dépenses |
| **Service externe** | API Frankfurter v2 | Fournit les taux de change EUR/USD→DZD |

---

## 5. Catalogue des fonctionnalités

### F1 — Inscription
- **Objectif** : créer un compte (username 3–30, email, mot de passe 8–128).
- **Acteur** : visiteur.
- **Scénario normal** : `POST /auth/register` → 201 + `UserRead` ; email
  normalisé en minuscules ; hash Argon2 (`pwdlib`, `PasswordHash.recommended()`).
- **Alternatives/erreurs** : doublon email/username → 409 ; validation → 422
  (handler dédié qui retire `input`/`ctx` des erreurs pour ne pas fuiter le
  mot de passe) ; `IntegrityError` 23505 → 409, autres → propagées.
- **Routes** : `app/api/routes/auth.py::register`.
- **Services/repos** : `auth_service.register_user`, `user_repository`.
- **Tests** : `test_auth.py` (doublons, hash jamais exposé, erreurs 422 sans
  echo du mot de passe, mapping IntegrityError).

### F2 — Connexion
- **Objectif** : obtenir un JWT Bearer.
- **Acteur** : utilisateur enregistré.
- **Scénario normal** : `POST /auth/login` (formulaire OAuth2, `username` =
  email) → 200 `{access_token, token_type:"bearer"}`.
- **Erreurs** : même message 401 « Incorrect email or password » pour email
  inconnu et mauvais mot de passe ; hash factice `_DUMMY_PASSWORD_HASH` vérifié
  pour égaliser les temps de réponse (anti-énumération).
- **Détails** : JWT HS256, `sub` = id utilisateur en chaîne, `exp` UTC
  (`JWT_EXPIRE_MINUTES=60`). Pas de refresh token ; « logout » = suppression
  côté client.
- **Tests** : `test_auth.py` (token absent/altéré/expiré/mauvais secret → 401,
  utilisateur supprimé → 401, spy sur le dummy hash).

### F3 — Profil courant
- `GET /users/me` → `UserRead` (id, username, email, created_at). 401 sans
  token valide. `get_current_user` (`app/api/deps.py`) parse le Bearer et
  recharge l'utilisateur en base (un token d'un utilisateur supprimé → 401).

### F4 — Groupes
- **Création** : `POST /groups` → 201 ; le créateur devient `created_by`
  (owner) **et** reçoit une ligne `group_members` (`joined_at` = now). Un seul
  `commit`.
- **Liste** : `GET /groups` → uniquement les groupes où l'utilisateur est
  membre actif (`left_at IS NULL`), tri par id.
- **Détail** : `GET /groups/{id}` → `GroupDetail` avec la liste des membres
  actifs (selectinload) ; 404 groupe inexistant, 403 non-membre.
- **Tests** : `test_groups.py` (17 tests : filtrage par adhésion, 403/404,
  ids hors bornes → 422, auth requise).

### F5 — Membres
- **Ajout** : `POST /groups/{id}/members` `{email}` → 201. Réservé au owner
  (`require_group_owner`). Email inconnu → 404 ; déjà membre actif → 409 ;
  **ancien membre → réactivation de la même ligne** (`left_at = NULL`,
  `joined_at` réinitialisé).
- **Retrait** : `DELETE /groups/{id}/members/{user_id}` → 204. Réservé au
  owner. Refus 409 si : cible = owner, **solde ≠ 0** (via
  `balance_service.load_group_balances` → `compute_balances`), ou **règlement
  PENDING** impliquant la cible. Le retrait pose `left_at` (soft delete) —
  jamais de DELETE physique.
- **Verrouillage** : `group_repository.get_for_update` (`SELECT ... FOR UPDATE`
  sur `groups`) avant lecture des soldes.
- **Tests** : `test_groups.py` (réactivation même ligne, solde non nul 409,
  PENDING entrant et sortant 409, solde zéro après COMPLETED → succès, owner
  non retirable, 404 membre absent).

### F6 — Dépenses
- **Création** : `POST /groups/{id}/expenses` → 201 `ExpenseRead`.
  Étapes (`expense_service.create_expense`) :
  1. Contrôle d'adhésion **sans verrou** (un non-membre ne déclenche jamais
     d'appel HTTP).
  2. Résolution du taux **avant** le verrou : DZD → 1 sans appel ; sinon cache
     `exchange_rates(base, DZD, date)` puis appel Frankfurter si absent.
  3. Verrou `FOR UPDATE` sur `groups`, puis re-contrôle actor/payer/tous les
     participants contre la liste fraîche des membres actifs.
  4. Calcul domaine : `convert` (arrondi HALF_UP au centime), puis
     `split_equal`/`allocate` appliqués **à `amount_dzd`** pour `share_dzd`
     (jamais conversion de chaque part).
  5. Un seul `commit` (`expenses` + `expense_shares` en cascade logique).
- **Validation 422** : montant > 0, ≤ 2 décimales, chaîne décimale uniquement
  (entiers/flottants rejetés) ; ≥ 1 participant sans doublon ; `equal` interdit
  les montants de parts ; `custom` exige la somme exacte ; tous les ids sont
  membres actifs ; `expense_date` non future (aujourd'hui = `Africa/Algiers`) ;
  `amount_dzd` plafonné à `MAX_DZD_AMOUNT`.
- **Lecture** : `GET /groups/{id}/expenses` (plus récent d'abord,
  selectinload shares), `GET /expenses/{id}` ; 404/403.
- **Suppression** : `DELETE /expenses/{id}` → 204 ; réservée au `created_by`
  ou au owner ; **409 si le payeur ou un participant a quitté le groupe**
  (protège l'intégrité des soldes des anciens membres).
- **Tests** : `test_expenses.py` (~30 tests : T6/T7 via API, quantification du
  taux avant conversion, aucun appel HTTP pour DZD ou cache hit, date future
  rejetée avant tout appel, 503 FX sans écriture, 422 tous cas, 403
  outsider/ancien membre, 409 suppressions, ordre de liste, ids hors bornes,
  auth requise, spy prouvant une seule requête de membres après verrou).

### F7 — Devises et taux
- `GET /currencies/rates?base=EUR&date=YYYY-MM-DD` → `CurrencyRateRead`
  (authentifié). `base` ∈ {DZD, EUR, USD} (trim + uppercase, sinon 422) ;
  `date` défaut = aujourd'hui `Africa/Algiers` ; date future → 422 **avant**
  cache ou HTTP.
- Service `currency_service.get_rate` : court-circuit DZD=1 ; cache
  `(base, "DZD", rate_date)` ; sinon `FrankfurterClient.fetch_rate`
  (`GET {base}/rate/{BASE}/DZD?date=…[&providers=…]`, timeout configurable) ;
  quantification à 8 décimales `ROUND_HALF_UP` **avant** stockage et conversion
  (le taux stocké = le taux utilisé) ; insertion `ON CONFLICT DO NOTHING` ;
  `source_date` = date renvoyée par l'API.
- Erreurs : timeout, non-200, JSON malformé, paire inattendue, taux ≤ 0 →
  `FrankfurterError` → `ExchangeRateUnavailableError` → **503**
  « Exchange rate unavailable, try again or enter the amount in DZD ». Jamais
  de taux deviné.
- **Tests** : `test_frankfurter.py` (endpoint v2, `providers`, parsing Decimal,
  10 scénarios d'échec), `test_expenses.py` (cache hit sans HTTP, 503 sans
  écriture, taux quantifié, endpoint rates fetch+cache).

### F8 — Soldes
- `GET /groups/{id}/balances` → liste des **membres actifs** avec
  `{user_id, username, balance}` en chaîne décimale.
- Formule domaine : `balance(u) = paid_dzd(u) − owed_dzd(u) + sent_completed(u)
  − received_completed(u)` — uniquement les règlements COMPLETED comptent.
- **Tests** : `test_settlements.py::test_t3_balances_and_suggestions_through_api`,
  `test_domain.py::test_t3…`, test de propriété.

### F9 — Suggestions de remboursement
- `GET /groups/{id}/settlements/suggested` → transferts calculés à la volée
  par `simplify_debts` (glouton : plus grand débiteur ↔ plus grand créditeur,
  égalités au plus petit user_id). **Jamais stocké**. Filtré sur les membres
  actifs. Non garanti minimal (T9 le prouve : 4 transferts alors que 3
  suffiraient).
- **Tests** : T3, T4, T5, T9 + test de propriété (seed fixe `random.Random
  (20261229)`, 100 itérations : sommes exactes, soldes nuls après transferts,
  ≤ n−1 transferts).

### F10 — Règlements
- **Création** : `POST /settlements` `{group_id, from_user_id, to_user_id,
  amount}` → 201, statut initial `PENDING`. L'acteur doit être **l'une des deux
  parties** et membre actif ; les deux parties doivent être membres actifs
  (sinon 422). **Limite** : `amount ≤ min(−balance[from] − pending_out[from],
  balance[to] − pending_in[to])` sinon 409 ; `from == to` → 422.
- **Confirmation** : `POST /settlements/{id}/confirm` → 200 ; **destinataire
  uniquement** ; statut PENDING requis (sinon 409) ; pose `settled_at`.
  Ordre des contrôles : permission 403 **avant** statut 409.
- **Annulation** : `POST /settlements/{id}/cancel` → 200 ; expéditeur ou
  destinataire ; PENDING requis ; `settled_at` reste NULL.
- **Liste** : `GET /groups/{id}/settlements` → plus récent d'abord.
- **Verrouillage** : verrou `FOR UPDATE` sur la ligne `groups` (via
  `_load_locked_settlement` ou directement), relecture avec
  `populate_existing=True`, un seul `commit`. Machine à états : PENDING →
  COMPLETED, PENDING → CANCELLED, rien d'autre.
- **Tests** : `test_settlements.py` (~25 tests : T8 via API, limite 409,
  deux PENDING ne dépassent pas la dette, pending_out, CANCELLED/COMPLETED hors
  limite, double confirm 409, 403 avant 409, 422 validations, 404, 401,
  ordre de liste, **tests de concurrence réels** sur deux sessions PostgreSQL
  avec détection d'attente via `pg_stat_activity` + `pg_blocking_pids`,
  tests de mutation documentés).

### F11 — Santé et transverse
- `GET /health` → `{"status":"ok"}` sans auth (sonde).
- CORS : origines explicites validées au démarrage (rejette `*` et liste vide),
  `allow_credentials=False`.
- Handler global `RequestValidationError` → 422 avec `detail` nettoyé.
- Toutes les routes groupe/dépense/règlement vérifient auth **et** adhésion
  côté serveur ; chargement par id jamais suffisant.

---

## 6. Règles métier

1. **Adhésion active** = `group_members.left_at IS NULL` ; une seule fonction
   `group_service.is_active_member` centralise le contrôle.
2. **Propriétaire** = `groups.created_by` (pas de table de rôles) ; non retirable.
3. **Devise de référence** : DZD. `share_dzd` et `amount_dzd` stockés ; les
   soldes n'utilisent **que** `share_dzd` ; le taux est figé à la création
   (`exchange_rate` jamais recalculé).
4. **Somme des parts = montant exact** dans la devise d'origine **et** en DZD
   (garanti par `split_equal`/`allocate` en centimes + validation domaine
   `share_centimes_total == amount_centimes`).
5. **Somme des soldes d'un groupe = 0.00** (conséquence de 4 + des règlements
   COMPLETED symétriques).
6. **PENDING/CANCELLED ne comptent pas** dans les soldes ; seul COMPLETED
   déplace l'argent (`+ sent − received` au `from_user`).
7. **Limite de règlement** : un PENDING ne peut pas engager plus que la dette
   nette restante (soldes − autres PENDING dans le même sens).
8. **Suppression de membre** : interdite si owner, solde ≠ 0 ou PENDING en
   cours → le « solde figé » d'un ancien membre ne peut pas être effacé.
9. **Suppression de dépense** : interdite si payeur/participant a quitté
   (sinon le solde de l'ancien membre deviendrait incohérent).
10. **Concurrence** : toute mutation de groupe (dépense, membre, règlement)
    sérialise sur `SELECT ... FOR UPDATE` de la ligne `groups` ; lecture des
    taux FX **hors** verrou ; relectures `populate_existing=True`.
11. **Montants** : `Decimal`/centimes uniquement, jamais de `float` ; JSON en
    chaînes ; ≤ 2 décimales côté saisie, taux à 8 décimales.
12. **Fuseau** : « aujourd'hui » = `Africa/Algiers` partout (dates de dépense,
    de taux, défauts Pydantic).
13. **Anti-énumération** : 401 identique pour email inconnu/mauvais mot de
    passe + vérification Argon2 sur hash factice ; emails uniques en
    minuscules (`CHECK email = lower(email)`).

---

## 7. Architecture technique

### Documentée (AGENTS.md + SPEC.md)
Architecture en couches stricte :

```
frontend (React/Vite) ──HTTP/JSON──► routes (FastAPI) ──► services ──► repositories ──► PostgreSQL
                                          │                   │              │
                                          │                   ├─ domain/ (fonctions pures)
                                          │                   └─ clients/ (Frankfurter)
                                          └─ schemas (Pydantic)
```

- `routes` : HTTP uniquement, mapping exceptions métier → codes HTTP.
- `services` : règles métier, autorisation, **frontière transactionnelle**
  (`db.commit()` uniquement ici).
- `repositories` : requêtes SQLAlchemy `select()`, `flush()` jamais `commit()`.
- `domain` : fonctions pures sans I/O (Decimal/centimes).
- `clients` : HTTP externe.
- `models` : SQLAlchemy 2.0 typé (`Mapped`, `mapped_column`).
- `schemas` : Pydantic v2, validation d'entrée.
- `core` : config (pydantic-settings), engine DB (`pool_pre_ping`), sécurité,
  dates.

### Réellement implémentée
**Conforme à la documentation**, à quelques nuances :

- Le frontend n'implémente **rien** de l'architecture prévue (pas de router,
  pas de store Zustand, pas de wrapper API).
- `app/services/__init__.py`, `repositories/__init__.py` etc. sont vides :
  les imports se font module par module (`from app.services import …`).
- Pas de seed, pas de CI : la spec les exige mais elles sont absentes.
- `database.py` crée l'engine à l'import (module-level), pas de factory —
  acceptable ici mais à noter pour la testabilité (contourné par
  `dependency_overrides[get_db]`).
- Dépendances **strictement descendantes** respectées : routes → services →
  repositories/domain/clients ; `domain` n'importe rien d'autre.
  `balance_service` est importé par `group_service` et
  `settlement_service` (service → service, justifié : adaptateur DB→domaine
  unique).

### Échanges
- **Frontend ↔ Backend** : prévu JSON REST + Bearer JWT ; **non câblé** (frontend
  statique). `VITE_API_URL` prévu mais inutilisé.
- **Backend ↔ PostgreSQL** : SQLAlchemy synchrone, psycopg 3, une session par
  requête (`get_db`), `autoflush=False`, `expire_on_commit=False`.
- **Backend ↔ Frankfurter** : `httpx.get` synchrone, timeout 5 s
  configurable, endpoint v2 `/rate/{BASE}/DZD` (pas l'API v1 sans DZD).
- **Transactions** : une seule transaction par requête mutante ; commit dans
  le service ; rollback explicite avant chaque exception métier ; verrou
  pessimiste ligne `groups`.

### Sécurité
- Argon2 (via `pwdlib`), JWT HS256 `algorithms=["HS256"]` strict, secret sans
  défaut (le démarrage échoue sans `JWT_SECRET`), `sub` en string.
- Autorisation serveur systématique : auth (401) → existence (404) →
  permission (403) → conflit métier (409) → validation (422).
- ORM uniquement (pas de SQL concaténé), paramètres liés ; `pg_insert` pour
  l'upsert de taux.
- CORS whitelist explicite, pas de credentials.
- Pas de hash/token dans les réponses (`UserRead` exclut
  `hashed_password` ; tests vérifient l'absence de `$argon2` dans le body).
- Handler 422 qui supprime `input`/`ctx` (évite de refléter le mot de passe).
- Rate limiting : **absent** (non spécifié). HTTPS : non géré (local).

---

## 8. Architecture du backend

```
app/
├── main.py                 create_app() : CORS, handler 422, 7 routeurs
├── core/
│   ├── config.py           Settings (pydantic-settings, .env, validation CORS)
│   ├── database.py         engine + SessionLocal + get_db
│   ├── security.py         Argon2 + JWT create/decode
│   └── dates.py            today_algiers() (Africa/Algiers)
├── domain/                 FONCTIONS PURES (aucun import FastAPI/SQLAlchemy)
│   ├── money.py            validate_money/amount, to/from_centimes, plafonds
│   ├── splits.py           split_equal, allocate (largest remainder)
│   ├── currency.py         convert (HALF_UP, 2 décimales)
│   └── balances.py         ExpenseRecord/SettlementRecord, compute_balances,
│                           simplify_debts (glouton)
├── models/                 Base + User, Group, GroupMember, Expense,
│                           ExpenseShare, ExchangeRate, Settlement (7 tables)
├── schemas/                common (Id, parse_money_string), user, group,
│                           expense, settlement, currency
├── repositories/           user, group (+verrous FOR UPDATE), expense,
│                           rate (upsert ON CONFLICT), settlement
├── services/               auth, group (+is_active_member central),
│                           expense, currency, balance (adaptateur),
│                           settlement ; exceptions métier par domaine
├── clients/
│   └── frankfurter.py      FrankfurterClient v2 + FrankfurterError
├── api/
│   ├── deps.py             get_db, get_current_user (Bearer), get_frankfurter_client
│   └── routes/             health, auth, users, groups, expenses,
│                           settlements, currencies
├── tests/                  conftest (vraie PG colocdz_test, alembic upgrade,
│                           TRUNCATE entre tests, override get_db) + 9 fichiers
└── alembic/                env.py + 1 migration initiale complète
```

Points notables :
- `get_frankfurter_client` est une dépendance remplaçable → tests sans réseau.
- `expense_service.create_expense` documente en commentaire ses 4 étapes
  (gate sans verrou → taux hors verrou → verrou + re-contrôles → écriture).
- Exceptions métier par service (`DuplicateUserError`, `GroupNotFoundError`,
  `ExpenseValidationError`, `SettlementLimitExceededError`…) traduites en HTTP
  par les routes — pattern « exception → status » uniforme.

---

## 9. Architecture du frontend

**État réel : squelette uniquement.**

- `frontend/src/App.jsx` : page statique « ColocDZ — Application en
  construction », aucun routing, aucun appel API.
- `frontend/src/main.jsx` : bootstrap React 19 `createRoot` + `StrictMode`.
- `frontend/src/index.css` : `@import 'tailwindcss'` (Tailwind v4 via
  `@tailwindcss/vite` dans `vite.config.js`).
- `package.json` : react, react-dom, vite, tailwind, eslint, prettier —
  **absents** : react-router, zustand, aucun client HTTP (ni axios ni fetch
  wrapper), aucune lib de formulaires.
- `.env.example` : `VITE_API_URL=http://localhost:8000` (prévu, inutilisé).
- `index.html` : `lang="fr"`, titre ColocDZ.
- Aucune page Login/Register/Dashboard/Group/Balances ; aucun état
  loading/empty/error ; aucun calcul centimes côté client.

**Conséquence pour la modélisation** : les diagrammes de cas d'utilisation et
de séquence frontend→backend devront être **projetés depuis SPEC §9** (spécifié)
plutôt que déduits du code.

---

## 10. Modèle de données

7 tables (`backend/app/models/`, migration
`alembic/versions/df7f852a117f_initial_schema.py` — cohente avec les modèles) :

```
users ──────────────┐
  id PK             │        groups ────────────────┐
  username UQ(30)   │          id PK               │
  email    UQ(320)  │          name(100)           │
  hashed_password   │          description(500)    │
  created_at        │          created_by FK→users  │
  CHECK email=lower │          created_at          │
                    │                              │
                    │   group_members              │
                    │     id PK                    │
                    │     group_id FK→groups       │
                    │     user_id  FK→users        │
                    │     joined_at, left_at NULL  │
                    │     UQ(group_id,user_id)     │
                    │                              │
                    │   expenses                   │
                    │     id PK                    │
                    │     group_id FK→groups       │
                    │     paid_by   FK→users       │
                    │     created_by FK→users      │
                    │     description(200)         │
                    │     amount N(12,2) >0        │
                    │     currency(3) in DZ/EU/USD │
                    │     exchange_rate N(18,8)>0  │
                    │     amount_dzd N(18,2)>0     │
                    │     split_type(20)           │
                    │     expense_date Date        │
                    │     created_at              │
                    │                              │
                    │   expense_shares             │
                    │     id PK                    │
                    │     expense_id FK→expenses   │
                    │                ON DELETE CASCADE
                    │     user_id FK→users         │
                    │     share_original N(12,2)≥0 │
                    │     share_dzd     N(18,2)≥0  │
                    │     UQ(expense_id,user_id)   │
                    │                              │
                    │   settlements                │
                    │     id PK                    │
                    │     group_id FK→groups       │
                    │     from_user_id FK→users    │
                    │     to_user_id   FK→users    │
                    │     amount N(18,2)>0         │
                    │     status in P/C/Ca         │
                    │     created_at, settled_at   │
                    │     CHECK from<>to           │
                    │                              │
exchange_rates ─────┘
  id PK
  base_currency(3), target_currency(3)
  rate_date Date, source_date Date
  rate N(18,8)>0, fetched_at
  UQ(base,target,rate_date)
```

- **Cardinalités** : User 1—n Group (via created_by) ; Group 1—n
  GroupMember n—1 User (un user ↔ un groupe au plus une ligne d'adhésion,
  réactivable) ; Group 1—n Expense ; Expense 1—n ExpenseShare n—1 User ;
  Group 1—n Settlement (deux FK users) ; ExchangeRate est une **table de cache
  globale** (pas rattachée aux groupes).
- Toutes les FK indexées ; toutes les contraintes CHECK/UNIQUE de SPEC §2
  présentes dans les modèles **et** dans la migration (vérifié ligne à ligne).
- `exchange_rates` n'a pas de FK (données externes en cache) — normal.
- `GroupMember` est une **entité d'association** porteuse (joined_at/left_at)
  plutôt qu'une simple table de jointure.
- Suppression d'utilisateur/groupe : **aucune cascade** ni endpoint — les
  utilisateurs et groupes ne peuvent pas être supprimés via l'API (les users
  sont supprimables uniquement en base, ce qui invalide leurs tokens).

---

## 11. API et principales interactions

| Méthode + chemin | Auth | Succès | Erreurs principales |
|---|---|---|---|
| `GET /health` | non | 200 | — |
| `POST /auth/register` | non | 201 | 409 doublon, 422 |
| `POST /auth/login` | non | 200 token | 401 identique |
| `GET /users/me` | Bearer | 200 | 401 |
| `POST /groups` | Bearer | 201 | 401, 422 |
| `GET /groups` | Bearer | 200 (mes groupes actifs) | 401 |
| `GET /groups/{id}` | Bearer+membre | 200 + membres | 404, 403 |
| `POST /groups/{id}/members` | owner | 201 | 404 user, 409 doublon, 403 |
| `DELETE /groups/{id}/members/{uid}` | owner | 204 | 404, 403, 409 (owner/solde/PENDING) |
| `POST /groups/{id}/expenses` | membre | 201 | 404, 403, 422, 409→non, **503 FX** |
| `GET /groups/{id}/expenses` | membre | 200 (récent→ancien) | 404, 403 |
| `GET /expenses/{id}` | membre | 200 | 404, 403 |
| `DELETE /expenses/{id}` | créateur/owner | 204 | 404, 403, 409 (membre parti) |
| `GET /groups/{id}/balances` | membre | 200 | 404, 403 |
| `GET /groups/{id}/settlements/suggested` | membre | 200 (calculé) | 404, 403 |
| `GET /groups/{id}/settlements` | membre | 200 (récent→ancien) | 404, 403 |
| `POST /settlements` | partie prenante | 201 PENDING | 404, 403, 422, 409 limite |
| `POST /settlements/{id}/confirm` | destinataire | 200 COMPLETED | 404, 403, 409 |
| `POST /settlements/{id}/cancel` | partie prenante | 200 CANCELLED | 404, 403, 409 |
| `GET /currencies/rates` | Bearer | 200 | 401, 422, 503 |

**Interactions clés** :
- Séquence type création de dépense : route → `expense_service` →
  `currency_service`/`rate_repository`/`FrankfurterClient` (HTTP externe) →
  verrou groupe → `domain` → commit.
- Le frontend n'effectue **aucun** appel aujourd'hui.

---

## 12. Tests et qualité

### Inventaire
- **Domaine pur** (`test_domain.py`, 511 lignes) : T1–T9 aux valeurs exactes de
  SPEC §10 + nombreux cas limites + **test de propriété** seedé (100
  itérations, oracles en centimes entiers indépendants).
- **API sur vraie PostgreSQL** (`colocdz_test`, migrations Alembic réelles,
  `TRUNCATE … RESTART IDENTITY CASCADE` entre tests) : auth (286 l.), groupes
  (488 l., 17 tests), dépenses (1006 l., ~30 tests), règlements (797 l., ~25
  tests), health/config/conftest/frankfurter.
- **Sécurité testée** : 401 partout, 403 non-membre/ancien membre sur chaque
  route, 403 avant 409, hash jamais exposé, erreurs 422 sans reflection,
  CORS refuse origine inconnue, garde `TEST_DATABASE_URL` finissant par
  `_test` (empêche de détruire la base de dev).
- **Concurrence testée** : deux sessions PostgreSQL réelles ; attente
  observée via `pg_stat_activity`/`pg_blocking_pids` (pas de sleep) ;
  double confirm, confirm/cancel concurrents, création concurrente → 409 ;
  mutations volontaires documentées (retrait du verrou → échec).
- **Réseau** : jamais — Frankfurter mocké via `monkeypatch` ou dependency
  override (`FakeFrankfurterClient` dans test_expenses).
- **Frontend** : aucun test (pas de Vitest configuré).

### Non couvert / à noter
- Pas de test e2e (exclu de v1).
- Pas de test de charge/endurance.
- `test_health.py` instancie `TestClient(app)` au niveau module (import-time)
  — mineur.
- Le retrait d'un membre dont le solde redeviendrait non nul via une dépense
  ultérieure n'est pas explicitement traité (la dépense exige des participants
  **actifs**, donc impossible par API ; par SQL direct seulement).
- Suppression de groupe / d'utilisateur : non implémentée, non testée (hors
  périmètre v1).

---

## 13. État réel d'implémentation (synthèse traçabilité)

| Fonctionnalité | Spécification | Implémentation | Tests | Fichiers |
|---|---|---|---|---|
| Register/login JWT | SPEC §5, §8 | ✅ complet | ✅ test_auth.py | routes/auth.py, services/auth_service.py, core/security.py |
| GET /users/me | SPEC §5 | ✅ | ✅ | routes/users.py, api/deps.py |
| Groupes CRUD (base) | SPEC §5 | ✅ (pas de PATCH/DELETE groupe — non spécifié) | ✅ | routes/groups.py, services/group_service.py |
| Membres add/remove/réactivation | SPEC §4, §5 | ✅ | ✅ | group_service, group_repository |
| Dépenses equal/custom | SPEC §3, §5 | ✅ | ✅ T6, T7 + ~30 tests | expense_service, domain/splits+currency |
| Conversion + cache taux | SPEC §7 | ✅ | ✅ | currency_service, frankfurter.py, rate_repository |
| Soldes | SPEC §3.4 | ✅ | ✅ T3,T8 | domain/balances.py, balance_service |
| Suggestions | SPEC §3.5 | ✅ (calculé, jamais stocké) | ✅ T4,T5,T9 + propriété | domain/balances.py: simplify_debts |
| Règlements + cycle de vie | SPEC §4, §5, §6 | ✅ | ✅ T8 + concurrence | settlement_service, settlement_repository |
| GET /currencies/rates | SPEC §5 | ✅ | ✅ | routes/currencies.py, currency_service |
| Frontend (toutes pages) | SPEC §9 | ❌ squelette statique | ❌ | frontend/src/App.jsx seul |
| Seed `python -m app.seed` | SPEC §11 | ❌ absent | — | — |
| CI GitHub Actions | SPEC §11 | ❌ `.github/` absent | — | — |
| i18n, e2e, reset pwd, emails, uploads, notifications, édition dépense | exclus v1 | n/a | n/a | — |

---

## 14. Incohérences et points à clarifier

1. **SPEC §11 non livré** : seed et CI spécifiés mais absents du dépôt
   (dernier commit = phase 5 ; phases « seed/CI » jamais mergées ou non
   prévues dans la roadmap réelle). À clarifier : reportées ou abandonnées ?
2. **Frontend quasi-vide** : SPEC §9 décrit 5 pages + wrapper API + Zustand +
   react-router ; le `package.json` ne contient même pas ces dépendances.
   L'audit des « fonctionnalités » côté UI ne peut reposer que sur la spec.
3. **`Group.description` NOT NULL** en base alors que SPEC §2 le liste sans
   préciser ; `GroupCreate` fournit `""` par défaut — cohérent en pratique.
4. **`AddMemberRequest.email`** n'a qu'une validation « non vide » (pas de
   format email) : un email malformé → 404 « User not found ». Acceptable mais
   à signaler.
5. **`username` non normalisé** (contrairement à l'email) : « Alice » et
  « alice » sont deux usernames distincts — la spec n'exige rien de plus.
6. **Payeur non participant** : rien n'interdit `paid_by ∉ participants` ;
   le payeur reçoit alors un solde créditeur sans part. Comportement cohérent
   avec la spec (qui n'exige pas que le payeur participe) mais à documenter
   dans les règles métier UML.
7. **`simplify_debts` non minimal** : assumé et testé (T9), à ne pas présenter
   comme « optimal » devant l'enseignant.
8. **Pas de suppression de groupe** : un groupe et ses membres partis restent
   en base indéfiniment ; l'API n'expose ni DELETE /groups ni DELETE /users.
   Hors périmètre v1 mais structurant pour le modèle de classes.
9. **Montants JSON** : la spec exige des chaînes ; Pydantic v2 sérialise
   `Decimal` en chaîne en mode JSON et les validateurs `mode="before"`
   rejettent int/float — conforme, mais la garantie dépend de Pydantic v2
   (pas d'annotation de sérialiseur explicite).
10. **`GET /groups/{id}/balances`** ne retourne que les membres actifs ; si un
    ancien membre avait un solde non nul (impossible via l'API grâce aux
    verrous, possible en écriture directe), la somme des soldes affichés
    ne serait pas nulle — limite inhérente au soft-delete.
11. **`test_health.py`** crée un `TestClient` à l'import : si la config est
    invalide, la collecte de tests échoue avant les fixtures — cosmétique.
12. **Versions récentes** : fastapi 0.170.1, starlette 1.11.2, pydantic 2.14.4
    (dates futures vs ma connaissance) — le `requirements.txt` est épinglé,
    conforme à AGENTS.md.

---

## 15. Proposition de diagrammes UML

Pour un module de Génie Logiciel, je recommande :

| # | Diagramme | Base factuelle |
|---|---|---|
| 1 | **Diagramme de cas d'utilisation** | Acteurs : Utilisateur, Propriétaire, Visiteur, Service Frankfurter. Cas : s'inscrire, se connecter, gérer groupe, gérer membres, saisir dépense, consulter soldes, consulter suggestions, enregistrer/confirmer/annuler règlement, consulter taux. Inclure `<<extend>>` pour erreurs (403/409/503) si voulu. |
| 2 | **Diagramme de classes métier** | User, Group, GroupMember, Expense, ExpenseShare, ExchangeRate, Settlement + notions Domain (Share, Balance, DebtTransfer). Cardinalités §10. |
| 3 | **Diagramme de classes de conception** | Couches routes/services/repositories/domain/models avec dépendances réelles (importés depuis le code). |
| 4 | **Diagramme de séquence — création de dépense** | Le plus riche : route → service → currency_service → cache → FrankfurterClient → verrou → domain → commit. Inclure la variante 503 et 403. |
| 5 | **Diagramme de séquence — règlement** | create (PENDING + limite), confirm (destinataire), cancel ; machine à états PENDING→COMPLETED/CANCELLED. |
| 6 | **Diagramme d'états — Settlement** | PENDING → COMPLETED / CANCELLED (états terminaux). |
| 7 | **Diagramme d'états — GroupMember** | ACTIF (left_at NULL) ↔ ANCIEN (left_at renseigné), réactivation. |
| 8 | **Diagramme de composants / déploiement** | React SPA ↔ FastAPI ↔ PostgreSQL ↔ Frankfurter API ; docker-compose (PG 16, port 5433 loopback). |
| 9 | **Diagramme de packages/backend** | arborescence `app/` avec stéréotypes couches et sens des dépendances (DAG). |
| 10 | **Diagramme d'activité — calcul des soldes** | compute_balances : paid − owed + sent − received (COMPLETED seuls) puis simplify_debts glouton. |

**Optionnel** : diagramme de classes du domaine financier (Value Objects
Money/Share en centimes, fonctions pures) pour illustrer la séparation
métier/technique.

---

## Annexe — Eléments inspectés / non inspectés

**Inspectés intégralement** : README, AGENTS.md, SPEC.md, AUDIT_NOTES.md,
docker-compose.yml, `.env.example` (backend+frontend), `pyproject.toml`,
`requirements.txt`, `package.json`, tout `app/` hors tests (main, core×4,
domain×4, models×7, schemas×6, repositories×5, services×6, clients×1,
api/deps+8 routes), migration Alembic initiale, conftest + test_domain +
test_auth + test_config + test_conftest + test_health + test_frankfurter,
frontend (App, main, index.css, vite.config, eslint.config, index.html).

**Inspectés partiellement** : `test_groups.py`, `test_expenses.py`,
`test_settlements.py` (~2300 lignes) — noms et structure des tests relevés,
corps non lus ligne à ligne (couverture déduite des noms + AUDIT_NOTES).

**Non inspectés** : `package-lock.json` (dépendances résolues), exécution
réelle des tests (non lancés — pas de venv ni de Docker démarré), historique
Git complet (log consulté, diffs non analysés), `alembic.ini` (partiellement).

**À savoir pour la suite** : le dépôt cloné est en
`/home/mahdi/Desktop/colocdz` (copie de travail locale, non modifiée hormis ce
rapport).
