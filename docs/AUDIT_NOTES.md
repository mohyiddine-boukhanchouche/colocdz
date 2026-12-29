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

## Phase 2 — Schéma, migration et authentification

### Fichiers créés / modifiés

- `backend/app/core/database.py` : moteur SQLAlchemy synchrone (`pool_pre_ping=True`),
  `SessionLocal`, dépendance `get_db`.
- `backend/app/core/security.py` : hachage Argon2 (`PasswordHash.recommended()`), création et
  décodage JWT HS256 (`sub` en chaîne, `exp` UTC).
- `backend/app/models/` : `base.py`, `user.py`, `group.py`, `expense.py`,
  `exchange_rate.py`, `settlement.py`, `__init__.py` (7 tables, clés étrangères,
  index, contraintes `CHECK`/`UNIQUE` et `ON DELETE CASCADE` sur `expense_shares`).
- `backend/app/schemas/user.py` : `UserCreate`, `UserRead`, `TokenResponse`.
- `backend/app/repositories/user_repository.py` : lectures/écriture utilisateur (flush
  seulement, jamais de commit).
- `backend/app/services/auth_service.py` : inscription, authentification, jeton, frontière
  transactionnelle (`commit`/`rollback`) et exceptions métier.
- `backend/app/api/deps.py` : dépendance `get_current_user` (Bearer, 401 si absent/invalide/expiré).
- `backend/app/api/routes/auth.py`, `backend/app/api/routes/users.py` et
  `backend/app/main.py` : `POST /auth/register` (201, 409 si doublon),
  `POST /auth/login` (formulaire OAuth2, 401 identique email inconnu/mot de passe faux),
  `GET /users/me` (200).
- `backend/alembic/env.py` et `backend/alembic/versions/df7f852a117f_initial_schema.py` :
  métadonnées attachées et première migration (toutes les contraintes de SPEC §2 vérifiées).
- `backend/app/tests/conftest.py` : fixtures PostgreSQL réel (`TEST_DATABASE_URL`), schéma
  par `alembic upgrade head`, `TRUNCATE ... RESTART IDENTITY CASCADE` entre tests, session
  et `TestClient` avec surcharge de `get_db`.
- `backend/app/tests/test_auth.py` : inscription, doublon 409, login, mauvais mot de passe
  401, jeton absent/expiré/altéré 401, absence du hash Argon2 dans toutes les réponses.

### Chemin d'une requête

`POST /auth/register` (frontend pas encore branché en Phase 2 ; appel testé via
`TestClient`) → `app/api/routes/auth.py` (`register`) → `app/services/auth_service.py`
(`register_user`, hachage Argon2, `commit`) → `app/repositories/user_repository.py`
(`get_by_email`, `get_by_username`, `add`) → SQLAlchemy (`select`/`INSERT`) → PostgreSQL
(table `users`). La réponse passe par `UserRead`, qui n'expose jamais `hashed_password`.

### Questions d'examen probables

1. **Pourquoi `email` est-il normalisé en minuscules et protégé par une contrainte `CHECK`
   en base ?**
   Pour qu'une même adresse ne puisse pas être enregistrée deux fois avec des majuscules
   différentes (`Alice@…` vs `alice@…`). La normalisation applicative assure la saisie et
   `CHECK (email = lower(email))` garantit l'invariant même pour une insertion directe.
2. **Pourquoi `get_current_user` renvoie-t-il 401 et non 403 pour un jeton absent, expiré
   ou altéré ?**
   Le client n'est pas authentifié (identité non prouvée), donc 401 avec
   `WWW-Authenticate: Bearer`. Le 403 est réservé à un utilisateur authentifié qui n'a pas
   le droit d'agir sur une ressource existante.
3. **Pourquoi le service est-il le seul à appeler `db.commit()` et pourquoi le repository
   ne fait-il que `flush()` ?**
   Le service délimite la transaction métier : en cas d'erreur (doublon `IntegrityError`),
   il fait `rollback` et rien n'est écrit. Le repository ne fait que construire la requête
   et `flush()` pour obtenir les ids, ce qui garde les règles et la transaction testables
   au bon niveau.

## Phase 3 — Groupes et membres

### Fichiers créés / modifiés

- `backend/app/models/group.py`, `backend/app/models/expense.py` : relations SQLAlchemy
  (`Group.members`, `GroupMember.user`, `Expense.shares`) utilisées avec `selectinload`.
- `backend/app/schemas/group.py` : `GroupCreate`, `GroupRead`, `GroupDetail`,
  `GroupMemberRead`, `AddMemberRequest`.
- `backend/app/repositories/group_repository.py` : requêtes groupes et membres, verrou
  `SELECT ... FOR UPDATE` (`get_for_update`), chargement des dépenses avec leurs parts et
  des règlements du groupe.
- `backend/app/services/group_service.py` : création/liste/détail des groupes, ajout et
  retrait des membres, exceptions métier, `is_active_member` comme unique vérification
  d'adhésion active, `require_active_member` / `require_group_owner`, contrôle du solde via
  `app.domain.compute_balances` et contrôle des règlements `PENDING`.
- `backend/app/api/routes/groups.py` et `backend/app/main.py` : `POST /groups`,
  `GET /groups`, `GET /groups/{id}`, `POST /groups/{id}/members`,
  `DELETE /groups/{id}/members/{user_id}` ; statuts 201/200/204/401/403/404/409/422.
- `backend/app/tests/test_groups.py` : création, liste filtrée par adhésion active, détail
  avec membres, autorisations owner/membre/externe, 404 groupe inexistant, ajout deux fois
  409, réactivation d'un ancien membre, retrait du propriétaire 409, solde non nul 409
  (dépense et part insérées directement en base), règlement `PENDING` 409, solde ramené à
  zéro par un règlement `COMPLETED`, authentification 401.

### Chemin d'une requête

`DELETE /groups/{id}/members/{user_id}` (frontend pas encore branché en Phase 3 ; appel
testé via `TestClient`) → `app/api/routes/groups.py` (`remove_member`) →
`app/services/group_service.py` (`remove_member`) →
`app/repositories/group_repository.py` (`get_for_update` : `SELECT ... FOR UPDATE` sur
`groups`, puis `list_expenses_with_shares` et `list_settlements`) → SQLAlchemy/PostgreSQL
→ `app.domain.compute_balances` vérifie le solde de la cible et le service vérifie
l'absence de règlement `PENDING` → `membership.left_at = now` → `db.commit()` →
réponse `204`. Une erreur d'autorisation ou de conflit fait `db.rollback()` avant de
renvoyer 403/404/409.

### Questions d'examen probables

1. **Pourquoi n'y a-t-il qu'une seule fonction `is_active_member` ?**
   Toutes les routes et règles qui doivent savoir si un utilisateur appartient encore au
   groupe passent par `group_repository.get_active_member` via `is_active_member`, qui
   exige `left_at IS NULL`. Cela évite qu'une route oublie le filtre `left_at` et laisse
   un ancien membre accéder au groupe ou être retiré/ajouté deux fois.
2. **Pourquoi verrouiller la ligne `groups` avant de retirer un membre ?**
   Sans verrou, deux requêtes concurrentes peuvent lire les mêmes soldes puis écrire en
   même temps (par exemple retirer un membre pendant qu'une dépense est créée). Le
   `SELECT ... FOR UPDATE` sur le groupe sérialise ces opérations ; on lit ensuite les
   dépenses et règlements, on décide, on écrit et on fait un seul `commit`.
3. **Comment la règle « le solde doit être 0 » est-elle vérifiée ?**
   Le service charge les dépenses (avec leurs parts `share_dzd`) et les règlements du
   groupe, construit des `ExpenseRecord` / `SettlementRecord` et appelle
   `compute_balances` du domaine pur. Les règlements `PENDING` et `CANCELLED` sont ignorés
   par le domaine ; un solde cible différent de `0.00`, ou la présence d'un règlement
   `PENDING` impliquant ce membre, renvoie 409 sans modifier `left_at`.

## Phase 4 — Devises, cache de taux et dépenses

### Fichiers créés / modifiés

- `backend/app/clients/frankfurter.py` : client HTTP v2 `/rate/{BASE}/DZD` (paramètre
  `providers` si configuré, timeout de configuration), parsing JSON avec
  `parse_float=Decimal, parse_int=Decimal`, validation `base`, `quote`, date et `rate > 0`,
  erreurs normalisées en `FrankfurterError`.
- `backend/app/repositories/rate_repository.py` : lecture du cache
  `(base_currency, target_currency, rate_date)` et insertion avec
  `INSERT ... ON CONFLICT DO NOTHING`.
- `backend/app/repositories/expense_repository.py` : lecture des dépenses avec
  `selectinload(Expense.shares)`, liste triée du plus récent au plus ancien, relecture avec
  `execution_options(populate_existing=True)`.
- `backend/app/services/currency_service.py` : raccourci DZD = 1 sans appel, cache d'abord,
  quantification du taux à 8 décimales en `ROUND_HALF_UP` avant stockage et conversion,
  `source_date` = date renvoyée par Frankfurter, erreur 503.
- `backend/app/services/expense_service.py` : création (contrôle d'adhésion sans verrou →
  taux → verrou groupe → recontrôle acteur/payeur/participants → écriture → un seul commit),
  liste, lecture et suppression (verrou groupe → relecture dépense avec `populate_existing`
  → permissions → contrôle des membres partis), calculs délégués à `app.domain`
  (`convert`, `split_equal`, `allocate`) et contrôle d'adhésion réutilisé depuis
  `group_service`.
- `backend/app/schemas/expense.py`, `backend/app/schemas/currency.py` : validation des
  montants en chaînes décimales, dates futures refusées (aujourd'hui en `Africa/Algiers`),
  parts égales/custom, réponses avec montants en chaînes.
- `backend/app/api/routes/expenses.py`, `backend/app/api/routes/currencies.py` : routes
  `POST/GET /groups/{id}/expenses`, `GET/DELETE /expenses/{id}`, `GET /currencies/rates`.
- `backend/app/api/deps.py` : dépendance `get_frankfurter_client` remplaçable en test.
- `backend/app/repositories/group_repository.py` : lecture d'adhésion avec
  `populate_existing` et liste des ids de membres actifs après verrou.
- `backend/app/main.py` : enregistrement des routeurs dépenses et devises.
- `backend/app/tests/test_expenses.py`, `backend/app/tests/test_frankfurter.py` : T6 et T7
  via l'API, validations 422, adhésions/payeur/participants, ancien membre 403, DZD et cache
  sans appel HTTP, échecs/timeout/malformed → 503 sans écriture, autorisations de lecture et
  suppression, suppression 409 si payeur/participant a quitté, tests client sans réseau.

### Chemin d'une requête

`POST /groups/{id}/expenses` (TestClient ou frontend plus tard) →
`app/api/routes/expenses.py` (`create_expense`) →
`app/services/expense_service.py` (`create_expense`) :
1. contrôle d'adhésion de l'acteur sans verrou (`group_service.is_active_member`), donc un
   non-membre est refusé en 403 avant tout appel HTTP ;
2. `app/services/currency_service.py` (`get_rate`) : DZD = 1 sans appel, sinon
   `rate_repository.get_by_pair_and_date` puis, si absent, `FrankfurterClient.fetch_rate`
   en HTTP avec timeout, quantification à 8 décimales, puis
   `rate_repository.insert_if_absent` (`ON CONFLICT DO NOTHING`) ;
3. `group_repository.get_for_update` (verrou `SELECT ... FOR UPDATE` sur `groups`), puis
   nouveau contrôle acteur, payeur et participants ;
4. calcul `convert` / `split_equal` ou `allocate` dans `app/domain`, ajout de `Expense` et
   `ExpenseShare` via `expense_repository.add_expense`, puis un seul `db.commit()` vers les
   tables PostgreSQL `expenses`, `expense_shares` et `exchange_rates`.

### Questions d'examen probables

1. **Pourquoi le verrou sur `groups` est-il pris après l'appel Frankfurter, et pourquoi
   relire avec `populate_existing` ?**
   Tenir un verrou de ligne pendant un appel réseau bloquerait toutes les opérations du
   groupe (et pourrait épuiser les connexions si l'API externe ralentit). On résout donc le
   taux d'abord, puis on verrouille le groupe pour sérialiser création/suppression de
   dépense et retrait de membre. Les lectures faites avant le verrou pouvant être périmées
   après l'attente, on relit les adhésions et la dépense avec `populate_existing=True`
   avant de décider.
2. **Pourquoi quantifier le taux à 8 décimales avec `ROUND_HALF_UP` avant de convertir et
   de stocker ?**
   La colonne `exchange_rate` est un `NUMERIC(18,8)` : si on convertissait avec un taux plus
   précis puis qu'on stockait un taux arrondi, `amount_dzd` ne correspondrait plus à
   `amount * exchange_rate` enregistré. En quantifiant une seule fois avant `convert`, le
   taux stocké et le taux utilisé sont identiques, et tout le calcul reste en `Decimal`
   (aucun `float`).
3. **Pourquoi `share_dzd` est-il calculé sur `amount_dzd` et non en convertissant chaque
   `share_original` ?**
   Convertir chaque part séparément ferait apparaître ou disparaître des centimes à cause
   des arrondis, et la somme des parts DZD pourrait différer de `amount_dzd`. Pour un
   partage égal on applique `split_equal(amount_dzd, ids)` et pour un partage personnalisé
   `allocate(amount_dzd, share_original)` (plus fort reste) : la somme des `share_dzd` vaut
   exactement `amount_dzd`, ce qui garantit aussi que la somme des soldes du groupe est
   nulle.

## Phase 5 — Soldes, suggestions et règlements

### Fichiers créés / modifiés

- `backend/app/schemas/common.py`, `backend/app/schemas/expense.py` :
  `parse_money_string` partagé (chaîne décimale uniquement, montant positif, au plus
  2 décimales, plafond adapté à la colonne), utilisé par les dépenses et les règlements.
- `backend/app/schemas/settlement.py` : `BalanceRead`, `SuggestedSettlementRead`,
  `SettlementCreate` (ids bornés `Id`, montant en chaîne, `from != to`),
  `SettlementRead` (montants sérialisés en chaînes JSON).
- `backend/app/repositories/settlement_repository.py` : relecture d'un règlement avec
  `execution_options(populate_existing=True)`, listes par groupe (ordre croissant pour les
  calculs, plus récent d'abord pour l'API), insertion avec `flush()` seulement.
- `backend/app/services/balance_service.py` : adaptateur unique base → domaine
  (`ExpenseRecord`, `SettlementRecord`, `compute_balances`), réutilisé par
  `group_service.remove_member` ; aucune formule de solde dupliquée.
- `backend/app/services/settlement_service.py` : soldes des membres actifs, suggestions
  via `simplify_debts` (jamais stockées), liste, création avec verrou groupe + contrôle
  des `PENDING` + limite, confirmation/résiliation avec verrou, relecture
  `populate_existing`, permission 403 avant statut 409, `settled_at` sur confirmation
  seulement.
- `backend/app/services/group_service.py` : `remove_member` appelle
  `balance_service.load_group_balances`.
- `backend/app/api/routes/settlements.py` et `backend/app/main.py` : six routes
  (`GET /groups/{id}/balances`, `GET /groups/{id}/settlements/suggested`,
  `GET /groups/{id}/settlements`, `POST /settlements`,
  `POST /settlements/{id}/confirm`, `POST /settlements/{id}/cancel`) et enregistrement
  du routeur.
- `backend/app/tests/test_settlements.py` : T3 et T8 via l'API, limite 409, deux
  `PENDING` qui dépassent la dette, seul le destinataire confirme, double confirmation
  409, annulation puis confirmation 409, 403 pour externe et ancien membre sur chaque
  nouvelle route, validations 422, 404, 401, ordre plus récent d'abord et test de
  concurrence déterministe sur deux sessions PostgreSQL réelles.
- `docs/AUDIT_NOTES.md` : cette section.

### Formes des réponses (montants en chaînes JSON)

- `GET /groups/{id}/balances` → liste des membres actifs :
  `{"user_id": 1, "username": "owner", "balance": "2333.33"}`.
- `GET /groups/{id}/settlements/suggested` → transferts calculés, jamais stockés :
  `{"from_user_id": 3, "to_user_id": 1, "amount": "2333.33"}`.
- `GET /groups/{id}/settlements` → liste triée du plus récent au plus ancien.
- `POST /settlements` (201), `POST /settlements/{id}/confirm` (200) et
  `POST /settlements/{id}/cancel` (200) → `SettlementRead` :
  `{"id", "group_id", "from_user_id", "to_user_id", "amount", "status", "created_at",
  "settled_at"}` ; `settled_at` vaut `null` tant que le règlement n'est pas confirmé.
- Erreurs : 401 sans jeton valide, 404 groupe/règlement inexistant, 403 non-membre /
  acteur non partie prenante / confirmation par un autre que le destinataire, 422
  validation (montant, ids bornés, parties hors groupe actif), 409 limite dépassée ou
  transition hors `PENDING`.

### Chemin d'une requête

`POST /settlements` (frontend pas encore branché en Phase 5 ; appelé par TestClient ou
futur formulaire « Record ») → `app/api/routes/settlements.py` (`create_settlement`) →
`app/services/settlement_service.py` (`create_settlement`) →
`app/repositories/group_repository.py` (`get_for_update` :
`SELECT ... FROM groups WHERE id = ... FOR UPDATE`) puis
`list_active_member_user_ids` → `app/services/balance_service.py`
(`load_group_balances` → `group_repository.list_expenses_with_shares` +
`settlement_repository.list_by_group` → `app.domain.compute_balances`) →
calcul des totaux `PENDING` et de la limite `min(-balance[from] - pending_out[from],
balance[to] - pending_in[to])` → `settlement_repository.add_settlement` (`flush()`) →
un seul `db.commit()` vers PostgreSQL (table `settlements`) → réponse `SettlementRead`.
Pour confirmer ou annuler : chargement du règlement, verrou sur la ligne du groupe,
relecture du règlement avec `populate_existing=True`, contrôle d'adhésion et de rôle
(403) avant le statut (409), écriture, `commit` unique.

### Preuve de verrouillage (concurrence)

Le test `test_concurrent_settlement_creation_waits_for_group_lock_then_returns_409`
utilise deux sessions PostgreSQL réelles : la session A verrouille la ligne du groupe et
insère un règlement `PENDING` de `2000.00` (flush sans commit) ; une seconde requête
HTTP est lancée dans un thread et le test attend d'observer dans `pg_locks` une
acquisition non accordée (`NOT granted`) avant de committer A. Il ne dépend donc pas
d'un délai fixe. Avec le verrou, la seconde requête attend, lit après le commit de A la
dette restante (`333.33`) et renvoie 409. En retirant temporairement
`.with_for_update()` de `get_for_update`, le même test échoue immédiatement avec
« second request finished before session A committed; it did not wait on the group row
lock », puis repasse au vert une fois le verrou restauré.

### Questions d'examen probables

1. **Pourquoi la création d'un règlement verrouille-t-elle la ligne du groupe avant de
   lire les soldes et les montants `PENDING` ?**
   Sans verrou, deux créations simultanées liraient le même solde et le même total
   `PENDING`, valideraient chacune une part de la dette et créeraient ensemble des
   règlements en attente dépassant la dette réelle. Le `SELECT ... FOR UPDATE` sur
   `groups` sérialise la création, la confirmation, l'annulation, les dépenses et le
   retrait de membre ; la seconde transaction attend puis relit l'état commité.
2. **Pourquoi les suggestions de remboursement ne sont-elles jamais stockées ?**
   Les suggestions sont une vue dérivée des soldes calculés par `compute_balances`, puis
   simplifiés par `simplify_debts`. Les stocker créerait une seconde source de vérité qui
   pourrait devenir obsolète après une dépense, une confirmation ou une annulation. Seul
   un règlement créé explicitement par un utilisateur existe en base (`PENDING`, puis
   `COMPLETED` ou `CANCELLED`).
3. **Pourquoi vérifier la permission (403) avant le statut (409) lors d'une confirmation
   ou annulation, et pourquoi relire avec `populate_existing=True` ?**
   Un utilisateur qui n'a pas le droit d'agir ne doit pas apprendre l'état interne du
   règlement : on répond d'abord 403, puis 409 seulement pour un acteur autorisé face à
   un règlement déjà traité. Après avoir attendu le verrou du groupe, la ligne chargée
   avant le verrou peut être périmée dans la session SQLAlchemy :
   `populate_existing=True` force la relecture de l'état réel (par exemple `COMPLETED`
   par une confirmation concurrente), ce qui garantit un 409 sur la double confirmation.

## Phase 5 — Correctifs de revue

### Fichiers modifiés

- `backend/app/repositories/settlement_repository.py` : `populate_existing=True` sur
  `list_by_group` (soldes et totals `PENDING`).
- `backend/app/repositories/group_repository.py` : `populate_existing=True` sur
  `list_expenses_with_shares` (soldes).
- `backend/app/tests/test_settlements.py` : détection d'attente corrigée via
  `pg_stat_activity` + `pg_blocking_pids` depuis une connexion `AUTOCOMMIT` ; tests de
  concurrence confirm/cancel sur deux sessions ; test `pending_out` (4 utilisateurs) ;
  tests `CANCELLED`/`COMPLETED` hors limite ; tests 403 avant 409 ; tests de relecture
  `populate_existing` des listes de règlements et de dépenses.
- `docs/SPEC.md` : `GET /groups/{id}/settlements` trié du plus récent au plus ancien ;
  `POST /settlements` avec `from_user_id`/`to_user_id` inactifs → 422.
- `docs/AUDIT_NOTES.md` : cette section.

### Preuve des mutations

Chaque nouveau test a été exécuté contre le code cassé volontairement puis restauré :
retrait de `pending_out` (201 au lieu de 409), suppression du filtre `status != PENDING`
(409 sur annulé/terminé), statut vérifié avant permission (409 au lieu de 403), retrait
de `populate_existing` (état `PENDING` ou ancien payeur conservé), retrait de
`with_for_update()` (la requête B n'attend pas le verrou du groupe et le test de
concurrence échoue), retrait de `populate_existing` sur `get_by_id` (B répond 200 au
lieu de 409). Tous les tests échouent sous mutation et repassent après restauration.

### Chemin d'une requête

`POST /settlements/{id}/confirm` → `app/api/routes/settlements.py` (`confirm_settlement`)
→ `app/services/settlement_service.py` (`confirm_settlement` → `_load_locked_settlement`,
`group_service.is_active_member`, contrôle du statut) → `app/repositories/group_repository.py`
(`get_for_update` : `SELECT ... FROM groups ... FOR UPDATE`) et
`app/repositories/settlement_repository.py` (`get_by_id` avec `populate_existing=True`)
→ PostgreSQL ; la transaction B attend le verrou de groupe tenu par A, puis relit le
statut commité par A et renvoie 409 sans modifier `status` ni `settled_at`.

### Questions d'examen probables

1. **Pourquoi ne pas compter toutes les lignes `pg_locks` pour détecter l'attente ?**
   Parce que `pg_locks` contient des verrous non accordés sans rapport (autres tables,
   autres transactions). On interroge `pg_stat_activity` pour la requête bloquée qui
   contient `FOR UPDATE` sur `groups` et on exige que `pg_blocking_pids(pid)` contienne
   le pid de la session A. La connexion de surveillance est en `AUTOCOMMIT` pour ne pas
   garder elle-même une transaction ouverte.
2. **Pourquoi `list_by_group` et `list_expenses_with_shares` doivent-ils relire avec
   `populate_existing=True` ?**
   SQLAlchemy garde les objets déjà chargés dans l'identité map de la session : sans
   relecture forcée, un règlement `PENDING` ou une dépense modifiée par une autre
   transaction resterait avec ses anciennes valeurs et les soldes/limites seraient faux.
3. **Pourquoi les règlements `CANCELLED` et `COMPLETED` ne doivent-ils pas entrer dans
   `pending_out`/`pending_in` ?**
   seuls les règlements `PENDING` représentent de l'argent promis mais pas encore
   déplacé ; un `COMPLETED` est déjà compté dans les soldes et un `CANCELLED` n'a plus
   d'effet. Les recompter réduirait doublement la limite disponible.
