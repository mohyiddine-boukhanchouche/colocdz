# 4. Spécifications fonctionnelles

Cas d'utilisation déduits de `docs/SPEC.md` §4–§5 et vérifiés dans le code.
Statut global : **tous implémentés et testés côté backend** ; les cas d'usage
frontend associés sont **spécifiés mais non implémentés**.

Légende des exceptions : `401` non authentifié · `403` authentifié mais non
autorisé · `404` ressource inexistante · `409` conflit d'état · `422`
validation · `503` service externe indisponible.

---

## UC-01 — S'inscrire

- **ID / nom** : UC-01 / Enregistrer un nouvel utilisateur
- **Acteur principal** : Visiteur · **Secondaires** : aucun
- **Préconditions** : aucune (service disponible)
- **Déclencheur** : `POST /auth/register` avec `{username, email, password}`
- **Scénario nominal** :
  1. Validation Pydantic : username 3–30, email 3–320 avec `@`, password 8–128.
  2. Email normalisé (strip + minuscules).
  3. Vérification unicité email puis username (`user_repository`).
  4. Hachage Argon2, insertion, `commit`, retour `UserRead` (id, username,
     email, created_at — jamais `hashed_password`).
- **Alternatifs** : email ou username déjà pris → 409 « Email or username
  already registered » ; `IntegrityError` SQLSTATE 23505 → même 409.
- **Exceptions** : 422 validation (réponse nettoyée de `input`/`ctx` pour ne
  pas refléter le mot de passe) ; 500 si IntegrityError non-unique.
- **Postconditions** : ligne `users` créée ; aucun token retourné (login séparé).
- **Règles** : `ck_users_email_lowercase`, `uq_users_email`, `uq_users_username`.
- **Fichiers** : `app/api/routes/auth.py::register`,
  `app/services/auth_service.py::register_user`, `app/schemas/user.py::UserCreate`.
- **Tests** : `test_auth.py` (création sans hash exposé, doublons 409, bornes
  password, mapping IntegrityError).

## UC-02 — Se connecter

- **ID / nom** : UC-02 / Obtenir un jeton d'accès
- **Acteur principal** : Utilisateur enregistré · **Secondaires** : aucun
- **Préconditions** : compte existant
- **Déclencheur** : `POST /auth/login` (formulaire OAuth2 : `username`=email,
  `password`)
- **Scénario nominal** : email normalisé → lookup → `verify_password` Argon2 →
  JWT HS256 `{sub: str(user_id), exp: now+JWT_EXPIRE_MINUTES}` → 200
  `{access_token, token_type:"bearer"}`.
- **Alternatifs** : email inconnu → vérification sur `_DUMMY_PASSWORD_HASH`
  (égalisation temps de réponse) puis 401 ; mauvais mot de passe → 401.
- **Exceptions** : 401 « Incorrect email or password » **identique** dans les
  deux cas (anti-énumération).
- **Postconditions** : aucun état serveur (token stateless) ; le frontend
  conserve le token et le supprime pour « logout ».
- **Fichiers** : `routes/auth.py::login`, `services/auth_service.py::authenticate_user`,
  `core/security.py::create_access_token`.
- **Tests** : `test_auth.py` (login OK, 401 uniforme, spy dummy hash,
  token altéré/expiré/mauvais secret → 401, utilisateur supprimé → 401).

## UC-03 — Consulter son profil

- **Acteur** : Utilisateur · **Préconditions** : Bearer valide
- **Déclencheur** : `GET /users/me`
- **Nominal** : `get_current_user` (deps.py) décodé JWT → recharge `User` en
  base → `UserRead`.
- **Exceptions** : token absent/malformé/expiré/utilisateur supprimé → 401.
- **Fichiers** : `routes/users.py`, `api/deps.py::get_current_user`.

## UC-04 — Créer un groupe

- **Acteur** : Utilisateur · **Préconditions** : authentifié
- **Déclencheur** : `POST /groups {name, description?}`
- **Nominal** : `group_service.create_group` → `Group` (created_by=acteur)
  + `GroupMember` (owner, joined_at=now) → un `commit` → 201 `GroupRead`.
- **Alternatifs/Exceptions** : nom vide après strip → 422 ; non authentifié → 401.
- **Postconditions** : owner membre actif ; `groups` + `group_members` écrits.
- **Fichiers** : `routes/groups.py`, `services/group_service.py::create_group`.
- **Tests** : `test_groups.py::test_create_group_adds_owner_and_detail_includes_members`.

## UC-05 — Lister / consulter les groupes

- **Acteur** : Utilisateur membre · **Préconditions** : authentifié
- **Déclencheurs** : `GET /groups` ; `GET /groups/{id}`
- **Nominal** : liste = groupes où `left_at IS NULL` pour l'utilisateur
  (`list_active_groups_for_user`) ; détail = `GroupDetail` + membres actifs
  (`selectinload`).
- **Alternatifs** : groupe inexistant → 404 ; non-membre (ou ancien membre) →
  403 ; id hors borne → 422 (`Id` : 1..2³¹−1).
- **Fichiers** : `routes/groups.py`, `group_service.list_groups/get_group_detail`,
  `repositories/group_repository.py`.
- **Tests** : `test_groups.py` (liste filtrée, détail owner/membre/externe,
  404, 403 ancien membre, ids hors bornes, 401).

## UC-06 — Ajouter un membre

- **Acteur principal** : Owner du groupe · **Secondaires** : utilisateur cible
- **Préconditions** : acteur owner actif ; email cible existant
- **Déclencheur** : `POST /groups/{id}/members {email}`
- **Nominal** : owner vérifié → lookup email → si jamais membre : nouvelle
  ligne `group_members` ; si ancien membre (`left_at` non NULL) : **réactivation
  de la même ligne** (`joined_at=now`, `left_at=NULL`) → 201 `GroupMemberRead`.
- **Alternatifs** : email inconnu → 404 ; déjà actif → 409.
- **Exceptions** : acteur non owner → 403 ; groupe inexistant → 404.
- **Postconditions** : cible membre actif.
- **Fichiers** : `group_service.add_member`, `schemas/group.py::AddMemberRequest`.
- **Tests** : `test_groups.py` (ajout, doublon 409, réactivation même ligne —
  vérifie `id` identique, owner vs membre vs externe, 404 email inconnu).

## UC-07 — Retirer un membre

- **Acteur principal** : Owner · **Secondaires** : membre cible
- **Préconditions** : acteur owner actif ; cible membre actif
- **Déclencheur** : `DELETE /groups/{id}/members/{user_id}`
- **Nominal** : `get_for_update` (verrou FOR UPDATE sur `groups`) → contrôles
  → `left_at=now` → `commit` → 204.
- **Alternatifs/Exceptions (tous 409 sauf mention)** : cible = owner ;
  **solde cible ≠ 0** (via `compute_balances`) ; **règlement PENDING**
  impliquant la cible (dans un sens ou l'autre) ; cible non active → 404 ;
  acteur non owner → 403.
- **Postconditions** : adhésion soft-deleted ; soldes inchangés ; historique
  des dépenses conservé.
- **Fichiers** : `group_service.remove_member`,
  `balance_service.load_group_balances`, `group_repository.get_for_update`.
- **Tests** : `test_groups.py` (solde non nul 409, PENDING entrant/sortant 409,
  succès après COMPLETED ramenant le solde à 0, owner non retirable, 404/403/401).

## UC-08 — Créer une dépense

- **Acteur principal** : Membre actif (peut aussi être le payeur) ·
  **Secondaires** : Frankfurter (si devise ≠ DZD et cache absent)
- **Préconditions** : authentifié, membre actif du groupe ; payload valide
- **Déclencheur** : `POST /groups/{id}/expenses`
- **Scénario nominal** :
  1. Adhésion vérifiée **sans verrou** (un non-membre ne déclenche aucun appel
     HTTP).
  2. Résolution du taux (UC-15) **avant** le verrou.
  3. `get_for_update` sur `groups` ; re-contrôle actor/payeur/participants
     contre les membres actifs fraîchement lus.
  4. `convert(amount, rate)` → `amount_dzd` (HALF_UP) ; parts :
     `split_equal`/`allocate` sur `amount` pour `share_original`, sur
     `amount_dzd` pour `share_dzd`.
  5. Insert `expenses` + `expense_shares` ; un `commit` → 201 `ExpenseRead`.
- **Alternatifs** : DZD → taux 1 sans HTTP ; cache hit → pas d'appel ; parts
  custom → `allocate` (largest remainder).
- **Exceptions** : 404 groupe ; 403 non-membre/ancien membre ; 422 validation
  (montant, doublons, somme custom, ids non membres actifs, date future,
  plafond DZD) ; **503** si Frankfurter indisponible → rien d'écrit.
- **Postconditions** : dépense + parts persistées ; taux éventuellement caché.
- **Fichiers** : `expense_service.create_expense` (commentaire des 4 étapes),
  `schemas/expense.py::ExpenseCreate`, `domain/splits.py`, `domain/currency.py`.
- **Tests** : `test_expenses.py` (T6/T7 via API, quantification taux, DZD/cache
  sans HTTP, date future avant appel, 503 sans écriture, ~15 cas 422, 403,
  spy « une seule requête de membres après verrou »).

## UC-09 — Lister / lire les dépenses

- **Acteur** : Membre actif · **Déclencheurs** : `GET /groups/{id}/expenses`,
  `GET /expenses/{id}`
- **Nominal** : liste triée `created_at DESC, id DESC` avec `selectinload`
  shares ; lecture unitaire par id.
- **Exceptions** : 404 groupe/dépense ; 403 non-membre ou ancien membre
  (vérifié sur le groupe **de la dépense**, pas sur un id fourni).
- **Fichiers** : `expense_service.list_group_expenses/get_expense`,
  `expense_repository`.
- **Tests** : ordre récent→ancien, scoping groupe, 403/404/401.

## UC-10 — Supprimer une dépense

- **Acteur** : Créateur de la dépense ou owner du groupe
- **Déclencheur** : `DELETE /expenses/{id}`
- **Nominal** : id→groupe → verrou groupe → relecture dépense
  (`populate_existing`) → contrôles → delete + commit → 204.
- **Exceptions** : 404 ; 403 (ni créateur ni owner, ou acteur non actif) ;
  **409 si payeur ou un participant a quitté le groupe** (protège le solde des
  anciens membres).
- **Postconditions** : dépense et ses parts supprimées (cascade) ; soldes
  recalculés implicitement à la prochaine lecture.
- **Fichiers** : `expense_service.delete_expense`,
  `expense_repository.delete_expense`.
- **Tests** : `test_expenses.py` (créateur/owner OK, autre membre 403,
  payeur parti 409, participant parti 409).

## UC-11 — Consulter les soldes

- **Acteur** : Membre actif · **Déclencheur** : `GET /groups/{id}/balances`
- **Nominal** : membres actifs + `load_group_balances` → `compute_balances`
  → `BalanceRead[]` (`user_id, username, balance` en chaîne). Positif = à
  recevoir, négatif = à payer.
- **Exceptions** : 404, 403.
- **Fichiers** : `settlement_service.get_balances`, `balance_service`.
- **Tests** : T3 via API (`test_t3_balances_and_suggestions_through_api`).

## UC-12 — Consulter les suggestions de remboursement

- **Acteur** : Membre actif · **Déclencheur** :
  `GET /groups/{id}/settlements/suggested`
- **Nominal** : soldes des membres actifs → `simplify_debts` (copie de
  travail, ne mute pas l'entrée) → liste `{from_user_id, to_user_id, amount}`.
  **Calculé à chaque appel, jamais persisté.**
- **Exceptions** : 404, 403. Si `simplify_debts` lève `ValueError` (soldes non
  nuls — impossible via API), 500.
- **Règles** : glouton, ≤ n−1 transferts, non minimal (T9).
- **Tests** : T3/T4/T5/T9, test de propriété.

## UC-13 — Consulter les règlements enregistrés

- **Acteur** : Membre actif · **Déclencheur** : `GET /groups/{id}/settlements`
- **Nominal** : `list_by_group_newest` → `SettlementRead[]` (id, group_id,
  from/to, amount, status, created_at, settled_at).
- **Exceptions** : 404, 403.
- **Tests** : `test_list_settlements_is_newest_first`.

## UC-14 — Enregistrer un règlement

- **Acteur principal** : expéditeur **ou** destinataire (l'acteur doit être
  partie prenante) · **Secondaires** : membres actifs des deux côtés
- **Préconditions** : authentifié ; `from_user_id ≠ to_user_id` ; montant
  chaîne décimale > 0 ≤ MAX_DZD
- **Déclencheur** : `POST /settlements {group_id, from_user_id, to_user_id,
  amount}`
- **Nominal** : verrou `FOR UPDATE` sur `groups` → contrôles → calcul soldes +
  totaux PENDING → limite → insert `status=PENDING` → `commit` → 201.
- **Alternatifs** : aucun autre chemin ; un règlement naît toujours PENDING.
- **Exceptions** : 404 groupe ; 403 acteur non membre ou non partie prenante ;
  422 ids non membres actifs / from==to / montant invalide ; **409 si
  `amount > min(−balance[from] − pending_out[from], balance[to] −
  pending_in[to])`**.
- **Postconditions** : règlement PENDING ; n'affecte **pas** les soldes.
- **Fichiers** : `settlement_service.create_settlement`.
- **Tests** : T8 via API, dépassement limite 409, deux PENDING cumulés 409,
  pending_out (4 users), CANCELLED/COMPLETED hors limite, acteur non partie
  403, validations 422, concurrence réelle → 409.

## UC-15 — Confirmer un règlement

- **Acteur principal** : **destinataire uniquement** (`to_user_id`)
- **Déclencheur** : `POST /settlements/{id}/confirm`
- **Nominal** : chargement + verrou groupe + relecture
  (`populate_existing`) → adhésion active (403) → `to_user_id == acteur`
  (403) → `status == PENDING` (409 sinon) → `status=COMPLETED`,
  `settled_at=now` → commit → 200.
- **Exceptions** : 404 ; 403 non-membre/autre que destinataire ; 409 si déjà
  COMPLETED/CANCELLED (double confirm incluse).
- **Postconditions** : le règlement entre dans les soldes
  (`+ sent − received` pour COMPLETED).
- **Tests** : T8, seul le destinataire confirme, double confirm 409,
  cancel→confirm 409, 403 avant 409, concurrence confirm/confirm.

## UC-16 — Annuler un règlement

- **Acteur principal** : expéditeur **ou** destinataire
- **Déclencheur** : `POST /settlements/{id}/cancel`
- **Nominal/Exceptions** : mêmes verrous et contrôles que UC-15, mais
  permission = partie prenante ; → `status=CANCELLED`, `settled_at` reste
  NULL → 200 ; non-PENDING → 409.
- **Postconditions** : règlement hors soldes et hors totaux PENDING (libère
  la limite).
- **Tests** : annulation par les deux parties, cancel→confirm 409,
  COMPLETED/CANCELLED ne consomment pas la limite.

## UC-17 — Consulter un taux de change

- **Acteur** : Utilisateur authentifié · **Déclencheur** :
  `GET /currencies/rates?base=EUR&date=YYYY-MM-DD`
- **Nominal** : `base` ∈ {DZD,EUR,USD} (sinon 422) ; `date` défaut = aujourd'hui
  `Africa/Algiers`, future → 422 **avant** cache/HTTP ; `get_rate` →
  `CurrencyRateRead {date, base, quote:"DZD", rate, rate_date, source_date}`.
- **Exceptions** : 401, 422, 503 FX.
- **Fichiers** : `routes/currencies.py`, `currency_service.get_rate_for_api`.
- **Tests** : fetch puis cache, date future sans appel ni cache, 503.

## UC-18 — Sonde de santé

- **Acteur** : infrastructure (Docker, CI, monitoring) · **Déclencheur** :
  `GET /health` → 200 `{"status":"ok"}`, sans auth, sans accès DB.
- **Tests** : `test_health.py` (+ CORS allow/deny).

---

## Récapitulatif acteurs × cas d'utilisation

| Cas d'utilisation | Visiteur | Membre | Owner | Destinataire | Expéditeur | Frankfurter |
|---|---|---|---|---|---|---|
| UC-01/02/03 Auth | ✔ | | | | | |
| UC-04/05 Groupes | | ✔ | | | | |
| UC-06/07 Membres | | | ✔ | | | |
| UC-08/09/10 Dépenses | | ✔ | ✔ (delete) | | | ✔ (si FX) |
| UC-11/12/13 Soldes/suggestions | | ✔ | | | | |
| UC-14 Règlement | | ✔ (partie) | | ✔ | ✔ | |
| UC-15 Confirm | | | | ✔ seul | | |
| UC-16 Cancel | | | | ✔ | ✔ | |
| UC-17/18 Taux/health | ✔ (rates: auth) | | | | | ✔ |
