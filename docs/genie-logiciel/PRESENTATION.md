# Présentation — ColocDZ (supports de soutenance)

## 1. Le projet en 30 secondes

ColocDZ est une application web de **partage de dépenses de colocation**
pour le contexte algérien : petits groupes de colocataires, dépenses en
DZD/EUR/USD, besoin d'un suivi exact et opposable des dettes.

- **Backend** : FastAPI + SQLAlchemy 2.0 (sync) + PostgreSQL 16, API REST
  JWT/Argon2, moteur financier **pur** (`app/domain/`) en `Decimal`/centimes.
- **Frontend** : React/Vite — **squelette uniquement** (honnêteté : le
  produit n'est pas encore utilisable ; backend complet et testé).
- **Externe** : Frankfurter v2 pour les taux EUR/USD → DZD, avec cache
  local et 503 explicite en cas de panne.

Le problème central : répartir des dépenses multi-devises **sans jamais
créer ni perdre un centime**, calculer qui doit quoi à qui, et enregistrer
des règlements **confirmés par les deux parties**.

## 2. Les invariants qui font la note

| Invariant | Où | Comment |
|---|---|---|
| Σ parts = montant exact (devise + DZD) | `split_equal`, `allocate` | arithmétique en centimes entiers, reste au plus petit user_id / plus forts restes |
| Σ soldes = 0,00 | `compute_balances` | `paid − owed + sent − received`, COMPLETED seuls |
| Jamais de float | `domain/*`, `parse_money_string` | `Decimal` + rejet des int/float JSON |
| Taux figé et traçable | `exchange_rate N(18,8)` sur la dépense | quantifié 8 décimales avant stockage **et** calcul |
| Pas d'appel HTTP sous verrou | `create_expense`, `create_settlement` | taux résolu avant `SELECT ... FOR UPDATE` |
| Sérialisation des mutations | `group_repository.get_for_update` | verrou ligne `groups` + `populate_existing` |

## 3. Les 20 diagrammes — comment les présenter

### Analyse (QUOI)

- **`use-case/dcu-systeme.puml`** — 4 acteurs (Visiteur, Utilisateur,
  Propriétaire en généralisation, Frankfurter + Supervision), 19 UC
  backend, includes = auth JWT partout, extends = appel FX optionnel.
  *Phrase clé* : « les erreurs HTTP sont des alternatives, pas des UC ».
- **`class/class-analysis.puml`** — 9 concepts métier : Utilisateur,
  Groupe, Adhesion (datée, `left_at`), Depense, PartDepense, TauxChange
  (cache global), Reglement (machine à états), Solde et TransfertSuggere
  **dérivés, jamais persistés**.

### Conception (COMMENT)

- **`class/class-conception.puml`** — les 6 packages réels
  (api/services/repositories/domain/models+schemas/clients+core) avec
  opérations et dépendances `<<use>>` vérifiées dans les imports.
- **`package/packages-backend.puml`** — le DAG : `domain` feuille pure,
  `clients` **sans** dépendance `app.*`, commit uniquement dans services.
- **`component/composants.puml`** — composants logiques + interfaces
  fournies/requises (REST JWT, session DB, domaine pur, HTTP externe).
- **`deployment/deploiement.puml`** — **dev local uniquement** :
  navigateur → uvicorn:8000 → PostgreSQL:5433 (Docker) → Frankfurter.
  Aucun déploiement de production (hors périmètre v1).

### Dynamiques

- **Séquences 01–08** — à présenter par paires :
  - *inscription* : Argon2, 409 doublon, JWT HS256, anti-énumération ;
  - *groupe/membres* : owner-only, réactivation même ligne, retrait
    conditionné (solde nul + pas de PENDING) sous verrou ;
  - *dépense equal/custom* : le rituel en 4 temps — adhésion **sans**
    verrou → taux **avant** verrou → `FOR UPDATE` + re-contrôles →
    calcul domaine → commit unique ;
  - *taux FX* : DZD→1, cache→HTTP→quantize→`ON CONFLICT DO NOTHING`→503 ;
  - *soldes/suggestions* : tout est **calculé à la volée**, jamais stocké ;
  - *règlement* : PENDING à la création (n'affecte rien), limite de dette
    avec `pending_out/in`, confirm = destinataire seul.
- **Activités ×5** — creation-depense (toutes les erreurs), calcul-parts
  (fork equal/custom), calcul-soldes, simplification-detttes (boucle
  glouton), cycle-reglement.
- **`state/cycle-vie-reglement.puml`** — strict : PENDING→COMPLETED
  (destinataire), PENDING→CANCELLED (les deux), rien d'autre.

## 4. Analyse vs Conception — la distinction à réciter

- **Analyse** (`class-analysis`, DCU, séquences métier) : *quoi* —
  concepts du domaine, acteurs, enchaînements observables. Aucun nom de
  classe technique (`ExpenseService`, `Session`…).
- **Conception** (`class-conception`, packages, composants, séquences
  fines) : *comment* — classes réelles, couches, verrous, injections,
  mapping exceptions→HTTP.
- Pont entre les deux : les séquences utilisent les **noms réels**
  (conception) mais racontent des **scénarios métier** (analyse) —
  choix assumé et documenté.

## 5. Choix architecturaux à justifier

1. **Domaine pur sans I/O** (`app/domain/`) → testable sans base, 25 tests
   unitaires + propriété seedée ; c'est LE choix structurant.
2. **Commit uniquement dans les services** → une transaction = une
   opération métier ; repositories flush-only.
3. **Verrou pessimiste sur la ligne `groups`** → point de sérialisation
   unique pour toutes les mutations concurrentes ; tests réels avec
   `pg_blocking_pids`.
4. **`populate_existing`** → contourne l'identity map SQLAlchemy pour
   relire l'état commité après attente du verrou.
5. **Taux résolu avant le verrou** → jamais d'appel HTTP en transaction.
6. **Soldes dérivés, jamais stockés** → source de vérité unique, pas de
   désynchronisation possible ; suggestions recalculées à chaque appel.
7. **JWT stateless + Argon2 + anti-énumération** → pas de table de
   sessions ; trade-off assumé : token non révocable.

## 6. Limites du projet (à assumer oralement)

- Frontend absent → pas de démonstration UI possible.
- CI/seed spécifiés mais absents.
- Simplification **gloutonne non minimale** (T9 le prouve : 4 transferts
  là où 3 suffisent) — la spec l'exige explicitement.
- Pas de rate limiting, pas de révocation JWT, pas de pagination,
  pas de modification de dépense (delete+recreate), pas de suppression
  de groupe/compte.
- Dépendance externe Frankfurter : panne → 503 propre, jamais de taux
  inventé.

## 7. Script de transitions utiles

- « Pourquoi Decimal et pas float ? » → IEEE-754 : 0.1+0.2≠0.3 ; en
  comptabilité on exige l'exactitude ; centimes entiers pour les divisions.
- « Pourquoi FOR UPDATE plutôt que optimistic locking ? » → les mutations
  sont rares (colocation) et doivent être sérialisées avec relecture des
  soldes : le verrou ligne est simple, correct, testé.
- « Pourquoi les soldes ne sont pas une table ? » → recalculer depuis les
  faits (expenses+shares+settlements COMPLETED) élimine toute anomalie de
  synchronisation ; coût acceptable à l'échelle d'un groupe.
- « Que se passe-t-il si Frankfurter tombe ? » → 503 explicite, rien
  d'écrit, l'utilisateur peut saisir en DZD (message d'erreur).
