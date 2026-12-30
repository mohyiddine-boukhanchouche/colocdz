# 7. Tests et validation

## 7.1 Stratégie de test

La stratégie est **« tests d'abord, code ensuite » de fait** (des commits
`test:` précèdent les `feat:` correspondants dans `git log`) et repose sur
quatre principes directeurs observables :

1. **Le domaine est testé sans infrastructure** : `app/domain/` ne dépend de
   rien → tests unitaires purs, rapides, déterministes.
2. **L'API est testée sur une vraie PostgreSQL** : pas de mock de base ; le
   schéma est construit par les **vraies migrations Alembic**
   (`alembic upgrade head` en fixture session), les tables sont vidées entre
   tests (`TRUNCATE … RESTART IDENTITY CASCADE`).
3. **Aucun test ne touche le réseau** : Frankfurter est remplacé par un fake
   (`FakeFrankfurterClient` dans `test_expenses.py`) ou monkeypatché
   (`test_frankfurter.py`).
4. **La concurrence est testée pour de vrai** : deux sessions PostgreSQL
   simultanées et observation de l'attente via `pg_stat_activity` +
   `pg_blocking_pids` — pas de `sleep` (AUDIT_NOTES Phase 5).

## 7.2 Infrastructure de test (`app/tests/conftest.py`)

- `TEST_DATABASE_URL` (défaut `postgresql+psycopg://…@localhost:5433/colocdz_test`)
  ; **garde** `ensure_test_database_url` : refus d'exécuter si le nom de base
  ne finit pas par `_test`.
- `Settings.model_config["env_file"] = None` + variables `TEST_ENV` forcées :
  les tests ignorent le `.env` du développeur (JWT_SECRET de test dédié,
  `CORS_ORIGINS` fixé, etc.).
- Fixture session `apply_migrations` : `alembic upgrade head`.
- Fixture autouse `clean_database` : TRUNCATE de toutes les tables publiques
  sauf `alembic_version`, `RESTART IDENTITY CASCADE`.
- Fixture `db_session` : session SQLAlchemy sur `TestSessionLocal`.
- Fixture `client` : `fastapi.testclient.TestClient` avec
  `app.dependency_overrides[get_db]` → session de test ; overrides nettoyés
  en teardown.

## 7.3 Catégories de tests

| Fichier | Type | Contenu |
|---|---|---|
| `test_domain.py` (511 l.) | Unitaire pur | T1–T9 SPEC §10 + validations + **propriété seedée** |
| `test_auth.py` (286 l.) | API + unitaire | register/login/me, 401/409/422, hash jamais exposé, dummy hash, IntegrityError |
| `test_config.py` | Unitaire | validation CORS (rejette `*`, liste vide) |
| `test_conftest.py` | Unitaire | garde `*_test` (6 URLs) |
| `test_health.py` | API | `/health` 200 sans auth, CORS allow/deny |
| `test_frankfurter.py` | Unitaire client | endpoint v2, providers, Decimal, 10 rejets |
| `test_groups.py` (488 l., 17 tests) | API/intégration | groupes, membres, retraits, soldes, 401/403/404/409/422 |
| `test_expenses.py` (1006 l., ~30 tests) | API/intégration | T6/T7, FX cache/503, validations, autorisations, suppression |
| `test_settlements.py` (797 l., ~25 tests) | API/intégration + concurrence | T3/T8, limites, machine à états, 403/409, verrous réels |

### Détail par catégorie

**Tests unitaires (domaine)** — `test_domain.py` :
- Valeurs exactes T1–T9 (SPEC §10) : split_equal, soldes T3, simplification
  T4/T5/T9, conversion T6/T7, statuts de règlements T8.
- Validations : montants nuls/négatifs/3 décimales rejetés ; `float` rejeté
  (`TypeError`) sur toutes les fonctions domaine ; soldes non nuls rejetés ;
  settlement vers soi rejeté.
- **Test de propriété** (`random.Random(20261229)`, 100 itérations) : sommes
  de parts exactes, soldes = 0, transferts ≤ n−1 et soldant tout le monde,
  entrée non mutée — avec oracle indépendant en centimes entiers.

**Tests d'API** — auth/groupes/dépenses/règlements : scénarios nominaux +
matrice d'erreurs (401/403/404/409/422/503) par route.

**Tests de sécurité** : 401 sur chaque route sans token ; 403 non-membre et
ancien membre sur **toutes** les routes de groupe ; ordre 403 avant 409 ;
`hashed_password`/`$argon2` jamais dans les réponses ; erreurs 422 sans
`input`/`ctx` ; CORS refuse `evil.example` ; token d'utilisateur supprimé → 401.

**Tests de validation** : bornes de champs, ids hors `Id` (path et body) → 422,
montants non-chaînes rejetés, doublons de participants, somme custom ≠
montant, dates futures, plafonds `MAX_*`.

**Tests de concurrence** (`test_settlements.py`) :
- `test_concurrent_settlement_creation_waits_for_group_lock_then_returns_409`
  et `test_concurrent_settlement_status_change_waits_for_group_lock` : deux
  sessions réelles, attente prouvée par `pg_blocking_pids`, puis 409 après
  commit du bloqueur.
- **Tests de mutation documentés** (AUDIT_NOTES) : retrait de `with_for_update`
  ou de `populate_existing` → échec ; restauration → vert.

## 7.4 Scénarios de validation clés (traçabilité SPEC §10)

| # | Scénario | Où testé |
|---|---|---|
| T1 | split_equal 100,00 / 3 → 33,34/33,33/33,33 | test_domain + test_expenses (T6) |
| T2 | split_equal 0,02 / 3 → 0,01/0,01/0,00 | test_domain |
| T3 | soldes 5000+3000 → +2333,33/+333,33/−2666,66 ; transferts | test_domain + test_settlements API |
| T4 | dettes {−1000,+600,+400} → 600+400 | test_domain |
| T5 | deux dépenses décalées → 1 transfert 500 | test_domain |
| T6 | 100 EUR ×150,25 equal → parts DZD 5008,34/33/33 | test_domain + test_expenses API |
| T7 | 10 EUR custom 3,33/3,33/3,34 → allocate DZD | test_domain + test_expenses API |
| T8 | PENDING n'affecte rien ; COMPLETED → 0/+333,33/−333,33 | test_domain + test_settlements API |
| T9 | glouton non minimal (4 transferts vs 3 possibles) | test_domain |
| — | propriété seedée 100 itérations | test_domain |
| — | FX down/timeout/malformed → 503 rien d'écrit | test_expenses, test_frankfurter |
| — | cache hit → client non appelé | test_expenses |
| — | double confirm → 409 ; confirm par non-destinataire → 403 | test_settlements |
| — | création concurrente → attente verrou → 409 | test_settlements |
| — | non-membre → 403 sur chaque route de groupe | test_groups, test_expenses, test_settlements |

## 7.5 Couverture et angles morts

**Couvert** : moteur financier (propriété incluse), toutes les routes, tous les
codes d'erreur métier, la concurrence sur le point critique (verrou groupe),
la non-fuite de secrets, l'absence de réseau.

**Non couvert / limites** :
- **Frontend : aucun test** (pas de Vitest/Jest configuré ; frontend = squelette).
- Pas de test e2e (explicitement exclu v1).
- Pas de test de performance/charge.
- Suppression de groupe / de compte : non implémentée → non testée.
- `test_health.py` instancie `TestClient(app)` à l'import (module level) —
  dépend de la config d'import, mineur.
- Chemins d'erreur 500 non simulés (sauf IntegrityError non-unique en auth).

## 7.6 Commandes de validation (AGENTS.md)

```bash
docker compose up -d --wait db
(cd backend && alembic upgrade head && ruff check . && ruff format --check . && pytest -q)
(cd frontend && npm run lint && npm run format:check && npm run build)
```

Backend : `ruff` (lint+format) + `pytest` sur `app/tests`. Frontend : ESLint +
Prettier + `vite build`. **Non exécutés dans le cadre de cet audit** (environnement
non installé) — la conformité est affirmée par `AUDIT_NOTES.md`, pas revérifiée.
