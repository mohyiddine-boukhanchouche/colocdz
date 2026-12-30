# Diagramme de composants — ColocDZ

## Fichier

- `composants.puml` → `composants.svg`

## Objectif

Présenter les **composants logiques** (pas des instances de
déploiement) : SPA, routes API, services, domaine, repositories,
client FX, core — avec interfaces fournies et requises.

## Éléments

- **SPA React** (`frontend/src`) : prévu (SPEC §9), **non implémenté**.
- **API Routes + deps** : HTTP, auth (`get_current_user`), injection.
- **Services métier** : règles + autorisation + `commit()` unique.
- **Domaine pur** : fonctions financières sans I/O.
- **Repositories + Models** : ORM, verrous `FOR UPDATE`,
  `populate_existing`.
- **Client FX** : `httpx` vers Frankfurter v2.
- **Core** : config, engine DB, JWT/Argon2, dates.
- **PostgreSQL 16**, **API Frankfurter v2** : systèmes externes.

Interfaces modélisées par éléments `interface` + dépendances
(`provided/required` non supporté par la version PlantUML utilisée —
choix documenté).

## Références fichiers

`backend/app/main.py`, `api/routes/*`, `api/deps.py`,
`services/*`, `domain/*`, `repositories/*`, `models/*`,
`clients/frankfurter.py`, `core/*`, `frontend/src/App.jsx`,
`docker-compose.yml`.

## Traçabilité

| Composant | Exigence | Test |
|---|---|---|
| API Routes | BF-01→18 | tous les `test_*.py` API |
| Services | règles métier | `test_settlements.py`, `test_groups.py` |
| Domaine | BNF-01/03 | `test_domain.py` |
| Repositories | BNF-16/17 | `test_expenses.py` (N+1, verrous) |
| Client FX | BF-10, BNF-18 | `test_frankfurter.py` |

## Limites

- Composants **logiques** : ne pas confondre avec les nœuds du
  diagramme de déploiement (instances concrètes).
- Le frontend n'ayant aucune interface réelle, ses interfaces sont
  marquées « prévues ».
