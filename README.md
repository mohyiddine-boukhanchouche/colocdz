# ColocDZ

ColocDZ est une petite application de partage de dépenses pour colocations en Algérie
(inspirée de Tricount/Splitwise) : groupes, dépenses partagées en DZD/EUR/USD, soldes,
remboursements enregistrés et remboursements suggérés.

La spécification fait foi : [`docs/SPEC.md`](docs/SPEC.md).
Les règles de travail de l'agent : [`AGENTS.md`](AGENTS.md).

## Prérequis

- Python 3.12+
- Node.js LTS + npm
- Docker + Docker Compose v2

## Démarrage

### 1. Base de données

```bash
docker compose up -d --wait db
```

PostgreSQL est exposé sur `localhost:5433` (le port 5432 est souvent déjà pris par un
PostgreSQL local). Le healthcheck crée la base de test `colocdz_test` si elle n'existe pas ;
la base `colocdz` est créée par l'image.

### 2. Backend

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # puis remplacer JWT_SECRET par une valeur aléatoire longue
alembic upgrade head
uvicorn app.main:app --reload
```

- API : <http://localhost:8000>
- Documentation : <http://localhost:8000/docs>
- Santé : <http://localhost:8000/health>

### 3. Frontend

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

- Application : <http://localhost:5173>

## Vérifications

Depuis la racine du dépôt, avec le virtualenv du backend activé :

```bash
docker compose up -d --wait db
(cd backend && alembic upgrade head && ruff check . && ruff format --check . && pytest -q)
(cd frontend && npm run lint && npm run format:check && npm run build)
```

## Structure

```
backend/
  alembic/            migrations
  app/
    api/routes/       routes HTTP
    clients/          clients HTTP externes (Frankfurter)
    core/             configuration
    domain/           fonctions pures (partage, conversion, soldes)
    models/           modèles SQLAlchemy
    repositories/     accès aux données
    schemas/          schémas Pydantic
    services/         règles métier et transactions
    tests/            tests pytest
  requirements.txt    dépendances Python épinglées
frontend/             React + Vite (JavaScript), Tailwind CSS v4
docker-compose.yml    PostgreSQL 16 (bases colocdz et colocdz_test)
docs/SPEC.md          spécification technique
```
