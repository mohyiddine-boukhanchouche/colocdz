# Diagramme de paquets — Backend ColocDZ

## Fichier

- `packages-backend.puml` → `packages-backend.svg`

## Objectif

Représenter l'organisation logique de `backend/app/` et les
dépendances d'import réelles entre packages.

## Éléments et dépendances

Packages : `api` (routes + deps), `services`, `repositories`,
`domain`, `models`, `schemas`, `clients`, `core`, `tests`,
+ `frontend` (prévu, non implémenté) et `main.py`.

Flèches `<<use>>` = dépendances réelles observées dans les imports :

- `api → services, core` ; `services → repositories, domain, clients,
  core, schemas, models` ; `repositories → models` ;
  `schemas → domain` (validation montants) ;
  `tests → api, services, domain, models`.
- **`clients` n'a aucune dépendance vers `app.*`** : `frankfurter.py`
  n'importe que stdlib + httpx (config injectée par `api/deps.py`) —
  corrigé lors de l'audit final (flèche `clients → core` erronée).
- **`domain` = feuille pure** : aucune dépendance sortante (ni
  FastAPI, ni SQLAlchemy, ni httpx, ni réseau) — vérifié par audit.
- `balance_service` = adaptateur DB → records domaine (service →
  service justifié).

## Références fichiers

Arborescence `backend/app/` ; `AGENTS.md` (règles d'architecture) ;
imports réels (`from app.domain import …`, `from app.repositories
import …`…) ; `docs/GL_AUDIT_REPORT.md` §8.

## Traçabilité

| Paquet | Exigence | Preuve |
|---|---|---|
| domain pur | BNF-16 | aucun import technique (audit) |
| services/commit | BNF-16 | `db.commit()` uniquement dans services |
| repositories/flush | BNF-16 | `flush()` sans `commit()` |
| tests | BNF-14 | conftest + 9 fichiers de tests |

## Limites

- Les dépendances intra-package (routes → services précis) sont
  détaillées dans `class-conception.puml`.
- Le package `frontend` est inclus pour la continuité mais marqué
  non implémenté.
