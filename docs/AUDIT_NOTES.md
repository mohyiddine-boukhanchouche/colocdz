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
   Une origine `*` ouvrirait l'API à n'importe quel site. `CORS_ORIGINS` est validée au
   démarrage (refuse `*` et une liste vide) et `allow_credentials=False`, car
   l'authentification utilise un Bearer token et non des cookies.
3. **Pourquoi `JWT_SECRET` n'a-t-il pas de valeur par défaut ?**
   Un secret par défaut serait connu de tous et permettrait de forger des jetons. Sans
   variable d'environnement (ou `.env`), Pydantic refuse de démarrer : c'est voulu.

## Phase 1 — Moteur financier (`app/domain/`)

### Fichiers créés

- `backend/app/domain/money.py` : `validate_money`, `validate_amount`, `to_centimes`,
  `from_centimes`.
- `backend/app/domain/splits.py` : `split_equal`, `allocate`.
- `backend/app/domain/currency.py` : `convert`.
- `backend/app/domain/balances.py` : `ExpenseRecord`, `SettlementRecord`,
  `compute_balances`, `simplify_debts`.
- `backend/app/domain/__init__.py` : exports publics.
- `backend/app/tests/test_domain.py` : T1–T9, validations (zéro/négatif/3 décimales),
  test de propriété avec `random.Random(20261229)` sur 100 itérations.

### Chemin d'une requête (à venir en Phase 5)

`GET /groups/{id}/balances` (frontend pas encore branché) → route → service (vérifie
l'adhésion, charge dépenses, parts et règlements via les repositories → PostgreSQL) →
`app.domain.compute_balances` puis `app.domain.simplify_debts` → réponse JSON avec montants
en chaînes. Le domaine n'est appelé par aucune route à ce stade : ce sont des fonctions pures.

### Questions d'examen probables

1. **Pourquoi `split_equal(100.00, 3)` donne-t-il 33.34, 33.33, 33.33 ?**
   Le total est converti en centimes entiers (10000) puis `divmod(10000, 3)` = (3333, 1).
   Le centime restant va au plus petit user_id : la somme des parts vaut exactement 100.00,
   sans créer ni perdre de centime.
2. **Pourquoi `allocate` utilise-t-il la méthode du plus fort reste ?**
   Chaque part reçoit la partie entière de sa quote-part exacte en centimes ; les centimes
   restants vont aux plus grands restes (égalité : plus petit user_id). La somme est exacte
   et chaque part reste à moins d'un centime de sa valeur proportionnelle exacte.
3. **Pourquoi les soldes n'utilisent-ils que `share_dzd` et pourquoi les règlements
   PENDING comptent-ils pour zéro ?**
   Le taux est figé au moment de la dépense ; utiliser `share_dzd` évite tout recalcul et
   garantit que la somme des soldes vaut 0.00. Un règlement PENDING n'est pas encore payé :
   seuls les COMPLETED déplacent réellement de l'argent, donc `+ sent - received` ne
   s'applique qu'à eux.
