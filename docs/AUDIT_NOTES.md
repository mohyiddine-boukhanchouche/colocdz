# Journal d'audit

## Phase 0 — Squelette du projet

### Fichiers créés / modifiés

- Racine : `.gitignore`, `docker-compose.yml`, `README.md`
- Backend : `alembic.ini`, `alembic/env.py`, `alembic/script.py.mako`,
  `alembic/versions/.gitkeep`, `pyproject.toml`, `requirements.txt`, `.env.example`
  (`.env` local ignoré), `app/main.py`, `app/core/config.py`,
  `app/api/routes/health.py`, `app/tests/conftest.py`, `app/tests/test_health.py`,
  packages vides `app/{models,schemas,repositories,services,clients,domain}/__init__.py`
- Frontend : `frontend/package.json`, `package-lock.json`, `vite.config.js`,
  `eslint.config.js`, `.prettierrc.json`, `.prettierignore`, `.env.example`,
  `index.html`, `src/main.jsx`, `src/App.jsx`, `src/index.css`
- Documentation : `docs/AUDIT_NOTES.md`

### Chemin d'une requête

`GET /health` (curl ou navigateur) → `app/main.py` (middleware CORS, création de l'app)
→ `app/api/routes/health.py` → réponse `{"status": "ok"}`. Aucun service, dépôt ni accès
base de données : la route de santé ne dépend que du processus. La page d'accueil frontend
est un simple composant statique et n'appelle pas encore l'API.

### Questions d'examen probables

1. **Pourquoi `GET /health` ne demande-t-il pas d'authentification ?**
   C'est une sonde de disponibilité utilisée par l'orchestrateur (Docker, CI, hébergeur).
   Elle ne renvoie aucune donnée sensible et doit répondre même si la base ou un jeton
   sont indisponibles.
2. **Pourquoi la liste CORS est-elle explicite au lieu de `*` ?**
   Avec `allow_credentials=True`, `*` est interdit par la spécification CORS et ouvrirait
   l'API à n'importe quel site. La liste vient de `CORS_ORIGINS` (séparée par des virgules),
   donc seule l'origine du frontend est autorisée.
3. **Pourquoi `JWT_SECRET` n'a-t-il pas de valeur par défaut ?**
   Un secret par défaut serait connu de tous et permettrait de forger des jetons. Sans
   variable d'environnement (ou `.env`), Pydantic refuse de démarrer : c'est voulu.
