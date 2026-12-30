# Diagramme de déploiement — ColocDZ

## Fichier

- `deploiement.puml` → `deploiement.svg`

## Objectif

Représenter l'**environnement de développement documenté** :
navigateur, backend uvicorn, conteneur PostgreSQL (Docker Compose),
service externe Frankfurter.

## Éléments

- **Machine de dev** : navigateur (SPA Vite :5173), processus
  `uvicorn app.main:app` (:8000, venv Python 3.12), Docker Engine avec
  conteneur `postgres:16-alpine` (volume `colocdz_pgdata`).
- **Internet** : API Frankfurter v2.
- Communications : HTTP JSON :8000 (Bearer JWT), TCP
  `127.0.0.1:5433` (psycopg), HTTPS `/rate/{B}/DZD` (timeout 5 s).
- Notes : variables d'environnement (`.env`), healthcheck Docker
  créant `colocdz` + `colocdz_test`, cache `exchange_rates`.

## Références fichiers

`README.md` (démarrage), `docker-compose.yml` (service `db`,
healthcheck, port loopback 5433), `backend/.env.example`,
`frontend/.env.example`, `docs/SPEC.md` §1.

## Traçabilité

| Élément | Exigence |
|---|---|
| PostgreSQL + migrations | BNF-14 (vraie base en test) |
| Frankfurter + cache | BF-10, BNF-18 |
| Config env | BNF-21 (SPEC §1) |
| CORS localhost:5173 | BNF-08 |

## Limites (important)

- **Développement local uniquement** : SPEC §0 exclut le
  déploiement. Pas de conteneur applicatif, pas de reverse proxy,
  pas de TLS, pas de production — ne pas présenter ce diagramme
  comme une architecture de production.
- Le frontend n'est pas encore déployable (squelette) : le nœud
  navigateur montre la cible SPEC §9.
