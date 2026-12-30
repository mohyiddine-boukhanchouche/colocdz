# 3. Expression des besoins

Conventions : chaque besoin a un identifiant (`BF-n` fonctionnel, `BNF-n`
non fonctionnel), une priorité (`Haute` / `Moyenne` / `Basse` — déduite de la
place dans SPEC §0 « In v1 » et de l'ordre des phases), un **statut**
(Spécifié / Implémenté / Testé / Partiel / Non implémenté) et une **origine**
(SPEC §n, AGENTS.md, code).

## 3.1 Besoins fonctionnels

| ID | Besoin | Priorité | Statut | Origine |
|---|---|---|---|---|
| BF-01 | Inscription d'un utilisateur (username, email, mot de passe) | Haute | Implémenté + testé | SPEC §5, §8 |
| BF-02 | Authentification par email + mot de passe, jeton Bearer JWT | Haute | Implémenté + testé | SPEC §5, §8 |
| BF-03 | Consultation de son profil (`GET /users/me`) | Haute | Implémenté + testé | SPEC §5 |
| BF-04 | Création d'un groupe (le créateur en devient owner et membre) | Haute | Implémenté + testé | SPEC §2, §5 |
| BF-05 | Liste des groupes dont je suis membre actif | Haute | Implémenté + testé | SPEC §5 |
| BF-06 | Détail d'un groupe avec ses membres actifs | Haute | Implémenté + testé | SPEC §5 |
| BF-07 | Ajout d'un membre par email (owner uniquement, réactivation d'un ancien membre) | Haute | Implémenté + testé | SPEC §4, §5 |
| BF-08 | Retrait d'un membre (owner uniquement, solde nul et pas de PENDING requis) | Haute | Implémenté + testé | SPEC §4, §5 |
| BF-09 | Création d'une dépense (description, montant, devise, payeur, date, split equal/custom) | Haute | Implémenté + testé | SPEC §3, §5 |
| BF-10 | Conversion du montant en DZD via taux figé (Frankfurter, cache) | Haute | Implémenté + testé | SPEC §3.3, §7 |
| BF-11 | Listing des dépenses du groupe (récent → ancien) et lecture unitaire | Haute | Implémenté + testé | SPEC §5 |
| BF-12 | Suppression d'une dépense (créateur ou owner ; 409 si payeur/participant parti) | Moyenne | Implémenté + testé | SPEC §4, §5 |
| BF-13 | Calcul des soldes par membre actif (DZD, COMPLETED seuls) | Haute | Implémenté + testé | SPEC §3.4 |
| BF-14 | Suggestions de remboursement par simplification de dettes gloutonne | Haute | Implémenté + testé | SPEC §3.5 |
| BF-15 | Consultation des taux de change DZD (endpoint `/currencies/rates`) | Moyenne | Implémenté + testé | SPEC §5 |
| BF-16 | Enregistrement d'un règlement (PENDING), limité par la dette nette | Haute | Implémenté + testé | SPEC §4, §5 |
| BF-17 | Confirmation d'un règlement (destinataire uniquement) | Haute | Implémenté + testé | SPEC §4, §5 |
| BF-18 | Annulation d'un règlement (expéditeur ou destinataire) | Haute | Implémenté + testé | SPEC §4, §5 |
| BF-19 | Interface React : Login, Register, Dashboard, Group, Balances | Haute | **Non implémenté** (squelette) | SPEC §9 |
| BF-20 | Wrapper API frontend : token, logout sur 401, affichage `detail` | Haute | **Non implémenté** | SPEC §9 |
| BF-21 | Formulaire de partage custom avec reste à répartir en centimes | Moyenne | **Non implémenté** | SPEC §9 |
| BF-22 | Seed de démonstration (`python -m app.seed`) | Moyenne | **Non implémenté** | SPEC §11 |
| BF-23 | Intégration continue (GitHub Actions) | Moyenne | **Non implémentée** | SPEC §11 |

### Détail des besoins fonctionnels critiques

- **BF-09** — Le besoin couvre les deux modes de répartition : `equal`
  (répartition exacte en centimes, reste au plus petit user_id) et `custom`
  (montants fournis, somme exacte exigée, réallocation en DZD par plus fort
  reste). Validation : ≥ 1 participant sans doublon, tous membres actifs,
  date non future (`Africa/Algiers`), montants en chaînes décimales.
- **BF-10** — Ordre de résolution : DZD → taux 1 sans appel ; cache
  `exchange_rates(base, DZD, date)` ; sinon appel Frankfurter v2 ; taux
  quantifié à 8 décimales `ROUND_HALF_UP` **avant** stockage et conversion ;
  `ON CONFLICT DO NOTHING`. Échec → 503, jamais de taux inventé.
- **BF-13** — Formule : `balance(u) = paid_dzd(u) − owed_dzd(u) +
  sent_completed(u) − received_completed(u)`. Invariant : somme des soldes = 0.
- **BF-14** — Glouton : plus grand débiteur ↔ plus grand créditeur, jusqu'à
  soldes nuls ; ≤ n−1 transferts ; **non minimal** (assumé).
- **BF-16** — Limite : `amount ≤ min(−balance[from] − pending_out[from],
  balance[to] − pending_in[to])` ; les PENDING sortants/entrants réduisent la
  capacité disponible.

## 3.2 Besoins non fonctionnels

| ID | Besoin | Priorité | Statut | Origine |
|---|---|---|---|---|
| BNF-01 | Exactitude financière : Decimal/centimes uniquement, aucun `float` en code monétaire | Haute | Implémenté + testé | AGENTS.md « Money » |
| BNF-02 | JSON : montants en chaînes décimales ; entrée refuse int/float | Haute | Implémenté + testé | SPEC §5 |
| BNF-03 | Somme des parts = montant exact (devise + DZD) ; somme des soldes = 0 | Haute | Implémenté + testé | SPEC §3, §10 |
| BNF-04 | Sécurité : auth + appartenance vérifiées côté serveur sur chaque route | Haute | Implémenté + testé | AGENTS.md, SPEC §4 |
| BNF-05 | Mots de passe : Argon2 (`PasswordHash.recommended()`) | Haute | Implémenté + testé | SPEC §8 |
| BNF-06 | JWT HS256, secret sans défaut, `sub` en chaîne, `exp` UTC | Haute | Implémenté + testé | SPEC §8 |
| BNF-07 | Anti-énumération : 401 identique email inconnu/mauvais mdp + hash factice | Moyenne | Implémenté + testé | code `auth_service.py` |
| BNF-08 | CORS : liste d'origines explicites, jamais `*`, pas de credentials | Haute | Implémenté + testé | SPEC §1, `config.py` |
| BNF-09 | Concurrence : sérialisation des mutations de groupe par verrou ligne `FOR UPDATE` | Haute | Implémenté + testé | SPEC §6 |
| BNF-10 | Jamais d'appel HTTP sous verrou ; taux résolu avant le verrou | Haute | Implémenté + testé | SPEC §6, AUDIT_NOTES Phase 4 |
| BNF-11 | Relecture `populate_existing` après attente de verrou | Haute | Implémenté + testé | SPEC §6 |
| BNF-12 | Erreurs HTTP normalisées : 401/403/404/409/422/503 | Haute | Implémenté + testé | SPEC §4, §5 |
| BNF-13 | Pas de fuite : hash/tokens jamais retournés ni logués ; erreurs 422 nettoyées | Haute | Implémenté + testé | AGENTS.md, `main.py` |
| BNF-14 | Tests : vraie PostgreSQL, schéma par Alembic, isolation par TRUNCATE, aucun réseau | Haute | Implémenté | SPEC §10 |
| BNF-15 | Base de test protégée : nom `*_test` obligatoire | Moyenne | Implémenté | `conftest.py` |
| BNF-16 | Maintenabilité : couches strictes, domaine pur sans I/O, repositories sans commit | Haute | Implémenté | AGENTS.md architecture |
| BNF-17 | Performance : `selectinload` anti-N+1, index sur toutes les FK | Moyenne | Implémenté | SPEC §2 |
| BNF-18 | Robustesse FX : timeout configurable, parsing strict, aucune devinette de taux | Haute | Implémenté + testé | SPEC §7 |
| BNF-19 | Ergonomie UI : états loading/empty/error, « Server is waking up… » > 4 s, 360 px, français | Haute | **Non implémenté** (frontend absent) | SPEC §9 |
| BNF-20 | CI : lint, format, tests, build sur push/PR | Moyenne | **Non implémentée** | SPEC §11 |
| BNF-21 | Config par environnement (`.env`, `pydantic-settings`) | Haute | Implémenté | SPEC §1 |
| BNF-22 | Traçabilité d'audit : journal de phases, chemins de requêtes | Basse | Implémenté | AGENTS.md, AUDIT_NOTES |

### Lecture des priorités

- **Haute** : tout ce qui touche à l'argent, à la sécurité ou au cœur du
  domaine — justifié par le critère de notation « financial accuracy,
  security » d'AGENTS.md.
- **Moyenne** : gestion des conflits, anti-énumération, performances,
  ergonomie — importantes mais non bloquantes pour un MVP.
- **Basse** : documentation de pilotage — nécessaire au contexte académique.

## 3.3 Besoins exclus (rappel SPEC §0)

Déploiement, UML formelle, ADR, i18n, e2e, réinitialisation de mot de passe,
emails, uploads, notifications, édition de dépense : **hors périmètre v1**,
non spécifiés comme besoins.
