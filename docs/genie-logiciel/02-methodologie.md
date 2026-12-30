# 2. Méthodologie de développement

## 2.1 Méthodologie identifiable

Le projet suit une **démarche incrémentale et itérative articulée en phases**,
visible dans l'historique Git (6 merges de branches `feat/phase-N-*`) et dans
`docs/AUDIT_NOTES.md` (une section par phase). Il ne s'agit pas d'un Scrum
formel : il n'y a ni Product Owner externe, ni backlog formalisé, ni daily
meetings. La méthode réelle est mieux décrite comme un **développement piloté
par les spécifications (spec-driven), en tranches verticales** : chaque phase
livre une capacité complète (domaine → schéma+auth → groupes → dépenses →
soldes/règlements) avec ses tests avant de passer à la suivante.

Les preuves :

- `git log` : branches `feat/phase-0-skeleton` → `feat/phase-5-balances`,
  chacune mergée par PR (#1 à #6) dans `main`.
- `docs/AUDIT_NOTES.md` : « Phase 0 » à « Phase 5 — Correctifs de revue », avec
  fichiers touchés, chemin d'une requête et questions d'examen par phase.
- `AGENTS.md` : « Do only the phase you were asked for. No extra features. »
- `docs/SPEC.md` : source de vérité unique, rédigée avant le code.

## 2.2 Organisation du développement

- **Spécification d'abord** : `docs/SPEC.md` fixe le comportement attendu ;
  `AGENTS.md` impose de s'arrêter et de demander en cas de contradiction.
- **Phases numérotées** : 0 squelette outillage → 1 moteur financier → 2
  schéma+migration+auth → 3 groupes/membres → 4 devises+dépenses → 5
  soldes/règlements (+ correctifs de revue).
- **Branche par phase** : convention `feat/<name>`, jamais de push direct sur
  `main` ; merges par pull request.
- **Commits petits et explicites** : `feat:`, `test:`, `fix:`, `docs:`,
  `chore:` (visible dans `git log`).
- **Règle TDD de fait** : dans plusieurs phases, les tests sont ajoutés avant
  ou avec l'implémentation (ex. `test: add failing settlement and balance API
  tests` avant `feat: add balances, suggested and recorded settlements`).

## 2.3 Gestion des fonctionnalités

- Périmètre figé par SPEC §0 : tout ce qui n'y est pas listé en « In v1 » est
  exclu ; les exclusions explicites (i18n, e2e, notifications…) empêchent la
  dérive de scope.
- Traçabilité : chaque phase documente dans `AUDIT_NOTES.md` les fichiers
  créés/modifiés, **un chemin de requête bout-en-bout** (frontend → route →
  service → repository → DB) et 3 questions d'examen — pratique de revue
  auto-portée.
- Gestion des écarts : quand la revue de phase 5 a trouvé des défauts
  (relectures périmées, `pending_out` incomplet, ordre des contrôles 403/409),
  une section « Phase 5 — Correctifs de revue » documente chaque mutation
  testée — gestion de la qualité par revue + tests de non-régression.

## 2.4 Tests et validation

La validation est **continue et outillée** :

- tests unitaires du domaine pur (`test_domain.py`) exécutables sans base ;
- tests d'intégration API sur une **vraie PostgreSQL** (`colocdz_test`,
  migrations Alembic réelles, `TRUNCATE` entre tests) ;
- réseau jamais sollicité : Frankfurter est mocké (dependency override /
  monkeypatch) ;
- garde-fou : `conftest.py` refuse toute base dont le nom ne finit pas par
  `_test` et neutralise le `.env` local pendant les tests ;
- tests de concurrence réels (deux sessions, observation de
  `pg_blocking_pids`) et tests de mutation documentés ;
- validations statiques : `ruff check`, `ruff format --check`, ESLint,
  Prettier, `tsc`-équivalent absent (frontend en JS), build Vite.

## 2.5 Intégration continue

**Spécifiée mais non implémentée** : SPEC §11 et AGENTS.md décrivent une CI
GitHub Actions (`.github/workflows/ci.yml` : service PostgreSQL, ruff, pytest,
lint/build frontend) sur push et pull_request. Le dossier `.github/` est
**absent** du dépôt au commit audité. Il n'y a donc pas d'intégration continue
effective : la validation repose sur l'exécution locale des commandes de
`AGENTS.md`.

## 2.6 Choix de stack et justification observable

| Choix | Preuve | Justification déductible |
|---|---|---|
| FastAPI + SQLAlchemy 2.0 **sync** + psycopg 3 | `requirements.txt`, `AGENTS.md` | Simplicité pédagogique, une session/transaction par requête |
| `Decimal`/centimes, jamais de float | `domain/money.py`, tests | Exactitude financière exigée par la spec |
| PostgreSQL `NUMERIC` | modèles + migration | Précision monétaire en base |
| Alembic | `alembic/` | Migrations versionnées, schéma testé en CI locale |
| Pydantic v2 | `schemas/` | Validation d'entrée déclarative, montants en chaînes |
| pwdlib Argon2 + PyJWT | `core/security.py` | Hachage moderne, tokens courts sans état serveur |
| React + Vite + Tailwind v4, JS (pas TS) | `frontend/package.json`, `AGENTS.md` | Frontend simple ; JS choisi explicitement (« do NOT use TypeScript ») |
| Frankfurter v2 | `clients/frankfurter.py` | API publique gratuite incluant DZD (v1 ne l'a pas) |

## 2.7 Ce que la méthodologie n'est pas

- Pas de TDD strict formalisé (tests écrits en parallèle, parfois après).
- Pas de définition de done contractuelle au-delà des « Checks » d'AGENTS.md.
- Pas de versioning sémantique ni de release (version API `0.1.0`, frontend
  `0.0.0`).
- Pas de déploiement continu ni d'environnement de staging.
