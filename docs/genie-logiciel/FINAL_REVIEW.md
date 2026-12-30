# Audit final — Documentation et modélisation UML de ColocDZ

Date : 2026-12-30 · Branche : `docs/genie-logiciel` · Périmètre audité :
`docs/genie-logiciel/01→07`, `docs/genie-logiciel/uml/**` (20 sources
`.puml`, 20 rendus `.svg`, 9 README), `docs/GL_AUDIT_REPORT.md`,
croisés avec `docs/SPEC.md`, `docs/AUDIT_NOTES.md`, `backend/app/**`,
`frontend/src/**`, `docker-compose.yml`, `AGENTS.md` et l'historique Git.

Méthode : relecture ligne à ligne des documents, vérification de chaque
affirmation factuelle contre le code, re-rendu PlantUML des 20 sources.

---

## 1. Vérification documentaire

### 1.1 `01-presentation.md` — CONFORME

- Problématique multi-devises, objectifs et périmètre fidèles à SPEC §0.
- Tableau « spécifié vs implémenté » exact : backend implémenté/testé,
  frontend/seed/CI absents — vérifié (`frontend/src/App.jsx` = page
  statique ; `.github/` inexistant ; pas de `app/seed.py`).
- Limites honnêtes : algorithme glouton non minimal (SPEC §3.5), pas de
  suppression de groupe/compte, pas de pagination, pas de modif de dépense.

### 1.2 `02-methodologie.md` — CONFORME

- Phases 0→5 + correctifs de revue confirmées par `git log` (PR #1–#6,
  branches `feat/phase-*`) et `AUDIT_NOTES.md`.
- « Spec-driven incrémental, pas Scrum » : formulation prudente et
  justifiée — aucune prétention de méthodologie non prouvée.
- CI « spécifiée mais non implémentée » : exact (SPEC §11 vs `.github/`
  absent).

### 1.3 `03-expression-des-besoins.md` — CONFORME avec 2 remarques

- 23 BF + 22 BNF : identifiants, priorités, statuts, origines cohérents.
- Chaque statut recoupé avec le code : BF-19→21 et BNF-19/20 marqués non
  implémentés — correct.
- Remarque R1 : les priorités sont « déduites » (ordre des phases SPEC) —
  assumé dans l'introduction du fichier ; acceptable pour un contexte
  académique, à assumer oralement.
- Remarque R2 : BNF-07 (anti-énumération) classé « Implémenté + testé » —
  vérifié : `_DUMMY_PASSWORD_HASH` + `verify_password` dans
  `auth_service.py:54-61`, test spy dans `test_auth.py`. Exact.

### 1.4 `04-specifications-fonctionnelles.md` — CONFORME

- 18 UC recoupés un à un avec routes/services :
  - UC-01/02 : register/login, 409/401, dummy hash — exact.
  - UC-06 : réactivation `left_at=NULL, joined_at=now` même ligne —
    exact (`group_service.py:118-131`).
  - UC-07 : verrous + 3 conditions 409 + 404/403 — exact
    (`group_service.py:139-170`).
  - UC-08 : ordre des 4 étapes (adhésion sans verrou → taux → verrou →
    écriture) — exact (`expense_service.py:57-134`).
  - UC-14 : limite `min(-bal[from]-pending_out, bal[to]-pending_in)` —
    exact (`settlement_service.py:112-133`).
  - UC-15/16 : ordre 403 avant 409, `populate_existing`, `settled_at`
    seulement à la confirmation — exact (`settlement_service.py:152-202`).
  - UC-17 : validations base/date avant cache/HTTP — exact
    (`currency_service.py:115-131`).
- Matrice acteurs×UC cohérente avec SPEC §4.

### 1.5 `05-analyse-metier.md` — CONFORME

- Formules `split_equal`, `allocate`, `convert`, `compute_balances`,
  `simplify_debts`, limite règlement : vérifiées ligne à ligne dans
  `domain/*.py` — y compris les tie-breaks « plus petit user_id » et le
  refus de mutation de l'entrée.
- Invariants (Σ parts = total, Σ soldes = 0, COMPLETED seuls) : exacts.
- `share_dzd` jamais conversion de `share_original` : exact (SPEC §3.3,
  `expense_service.py:94-103`).

### 1.6 `06-architecture-logicielle.md` — CONFORME

- Couches, responsabilités, DAG : vérifiés par les imports réels.
- `db.commit()` uniquement dans services : vérifié par grep — aucun
  `commit(` dans `api/`, `repositories/`, `domain/`, `clients/` ;
  `commit` présent dans `services/*` et `get_rate_for_api`
  (`currency_service.py` — un service, donc conforme).
- `flush()` sans `commit()` dans repositories : vérifié.
- Verrous `FOR UPDATE` + `populate_existing` : vérifiés
  (`group_repository.py:11-17`, `settlement_repository.py:7-13`,
  `expense_repository.py`, `group_repository.get_active_member`).
- Table §6.5 « documenté vs réel » : exact.

### 1.7 `07-tests-validation.md` — CONFORME, honnête

- Comptes de tests réels : `test_domain` 25, `test_auth` 17,
  `test_groups` 17, `test_expenses` 26, `test_settlements` 26,
  `test_frankfurter` 3, `test_health` 3, `test_config` 2,
  `test_conftest` 2 (`grep -c "def test"`).
- Déclaration explicite « non exécutés dans le cadre de cet audit » —
  honnêteté à conserver.
- Angles morts correctement listés (frontend sans tests, pas de charge,
  pas de 500 simulés).

---

## 2. Vérification UML

### 2.1 Méthode

Relecture des 20 sources `.puml` + comparaison systématique avec le code.
Rendu `java -jar plantuml-asl-1.2026.10.jar -Playout=smetana -tsvg` :
**20/20 SVG régénérés sans erreur après corrections**.

### 2.2 Incohérences trouvées et corrigées (5)

| # | Fichier | Défaut | Gravité | Correction |
|---|---|---|---|---|
| E1 | `package/packages-backend.puml` | Flèche `clients → core` **fausse** : `frankfurter.py` n'importe aucun `app.*` | Moyenne (relation inexistante) | Flèche supprimée, commentaire explicite ; README mis à jour |
| E2 | `component/composants.puml` | `CORE fournit « utilisateur courant JWT »` : faux, `get_current_user` est dans `api/deps.py` | Moyenne | `API fournit USR` ; `CORE fournit DBI+CFG` ; note sur la chaîne deps→auth_service→security |
| E3 | `use-case/dcu-systeme.puml` | Auto-`<<extend>>` de `uc_rate` (invalide) ; `<<include>>` suggestions→soldes injustifié ; `<<extend>>` « 503 » confond erreur et UC | Moyenne (notation) | Auto-extend et include supprimés ; `<<extend>>` vers Frankfurter conservé (optionnel, justifié) ; erreurs en notes |
| E4 | `class/class-analysis.puml` | `Utilisateur 1 — 1..* Adhesion` : un utilisateur peut n'avoir aucun groupe | Faible | Corrigé en `0..*` |
| E5 | `sequence/05-taux-change` | « commit uniquement si taux inséré » : `get_rate_for_api` commit systématiquement (no-op sur hit) | Faible | Note corrigée |

Toutes les corrections sont tracées dans `uml/VALIDATION_UML.md` §
« Corrections de l'audit final » et reflétées dans les README de dossier.

### 2.3 Diagrammes vérifiés sans défaut

- **Séquences 01–08** : en-têtes, ordre des appels, fragments `alt/opt`,
  codes HTTP et messages d'erreur conformes aux routes/services relus.
  Points forts vérifiés : taux résolu **avant** le verrou (seq 03/05),
  relecture `populate_existing` post-verrou (seq 08), ordre 403 avant 409.
- **Activités ×5** : flux et gardes conformes aux services ; fork
  equal/custom correct ; boucle glouton fidèle à `simplify_debts`.
- **États-transitions** : strictement PENDING→COMPLETED/CANCELLED +
  `[ * ]` init/final — rien d'inventé ; CHECK DB cohérent.
- **Classes conception** : classes, opérations et dépendances
  `<<use>>` conformes aux imports réels (y compris
  `SettlementRoute → GroupService` pour les exceptions, exact).
- **Déploiement** : dev local uniquement, ports 8000/5173/5433, healthcheck
  des 2 bases, absence de production — conforme à `docker-compose.yml`,
  `.env.example`, README.

### 2.4 Choix de modélisation assumés (défendables)

- `<<include>>` « S'authentifier » sur chaque UC protégé : simplification
  classique et justifiée par `get_current_user` systématique.
- Soldes et transferts suggérés comme **classes dérivées** (stéréotype
  note, jamais persistées) : fidèle au code.
- `Adhesion` comme classe d'association plutôt qu'attribut : justifié par
  ses propres attributs (`joined_at`, `left_at`) et sa contrainte
  d'unicité.
- DCU sans numérotation UC-xx : les UC sont nommés ; la correspondance
  avec UC-01→18 de `04-specifications-fonctionnelles.md` est bijective
  et documentée dans `use-case/README.md`.

---

## 3. Traçabilité globale

Matrice besoin → UC → diagramme → code → test (détail par besoin dans
`uml/*/README.md` et `04-specifications-fonctionnelles.md`) :

| Besoin | UC | Diagramme(s) | Code | Test |
|---|---|---|---|---|
| BF-01 Inscription | UC-01 | DCU, seq-01 | `routes/auth.py`, `auth_service.register_user` | `test_auth.py` |
| BF-02 Login JWT | UC-02 | DCU, seq-01 | `auth.py::login`, `security.py` | `test_auth.py` |
| BF-03 Profil | UC-03 | DCU, seq-01 | `users.py`, `deps.py` | `test_auth.py` |
| BF-04 Créer groupe | UC-04 | DCU, seq-02 | `group_service.create_group` | `test_groups.py` |
| BF-05/06 Groupes | UC-05 | DCU, seq-02 | `group_service.list/get` | `test_groups.py` |
| BF-07 Ajouter membre | UC-06 | DCU, seq-02 | `group_service.add_member` | `test_groups.py` |
| BF-08 Retirer membre | UC-07 | DCU, seq-02 | `group_service.remove_member` | `test_groups.py` |
| BF-09 Dépense | UC-08 | DCU, seq-03/04, act-creation, act-parts | `expense_service`, `splits.py`, `schemas/expense.py` | `test_expenses.py`, `test_domain.py` |
| BF-10 Conversion FX | UC-08/17 | seq-03/05, act-creation | `currency_service`, `frankfurter.py`, `rate_repository` | `test_expenses.py`, `test_frankfurter.py` |
| BF-11 Lire dépenses | UC-09 | DCU | `expense_service.list/get` | `test_expenses.py` |
| BF-12 Supprimer dépense | UC-10 | DCU | `expense_service.delete_expense` | `test_expenses.py` |
| BF-13 Soldes | UC-11 | seq-06, act-soldes | `settlement_service.get_balances`, `balances.py` | `test_settlements.py`, `test_domain.py` |
| BF-14 Suggestions | UC-12 | seq-06, act-detttes | `simplify_debts`, `balance_service` | `test_domain.py` (T4/T5/T9) |
| BF-15 Taux API | UC-17 | seq-05 | `currencies.py`, `get_rate_for_api` | `test_expenses.py`, `test_frankfurter.py` |
| BF-16 Créer règlement | UC-14 | DCU, seq-07, act-reglement | `settlement_service.create_settlement` | `test_settlements.py` (concurrence incluse) |
| BF-17 Confirmer | UC-15 | DCU, seq-08, state, act-reglement | `confirm_settlement` | `test_settlements.py` |
| BF-18 Annuler | UC-16 | DCU, seq-08, state, act-reglement | `cancel_settlement` | `test_settlements.py` |
| BF-19→21 Frontend | — | DCU (note), composants, déploiement (marqué « prévu ») | `App.jsx` (squelette) | aucun (non implémenté) |
| BF-22 Seed | — | aucun | absent | absent |
| BF-23 CI | — | aucun | `.github/` absent | absent |
| BNF-01→03 Exactitude | transversal | act-parts, act-soldes | `domain/*` | `test_domain.py` + propriété |
| BNF-04→08 Sécurité | transversal | DCU, seq-01/02 | `deps.py`, `security.py`, routes | `test_auth/groups/expenses/settlements` |
| BNF-09→11 Concurrence | UC-07/08/10/14→18 | seq-02/03/08 | `get_for_update`, `populate_existing` | tests concurrence `pg_blocking_pids` |
| BNF-12→15 Erreurs/fuites/tests | transversal | toutes séquences | routes, `main.py`, `conftest.py` | toute la suite |
| BNF-16→18 Archi/robustesse | transversal | packages, composants, seq-05 | couches, `frankfurter.py` | `test_config`, `test_frankfurter` |
| BNF-19→20 UI/CI | — | composants (marqué prévu) | absent | absent |
| BNF-21/22 Config/audit | transversal | déploiement | `config.py`, `AUDIT_NOTES.md` | `test_config.py` |

### Besoins non couverts par un diagramme dédié

- **BF-12 (suppression de dépense)** : couvert par le DCU et le code,
  mais pas de diagramme de séquence dédié — justifié : flux simple
  (verrou → contrôles → delete), déjà illustré par seq-02 (retrait
  membre, même patron de verrou).
- **BF-19→21 (frontend)** : aucune séquence/activity — **justifié** :
  non implémenté ; le modéliser en séquence réelle serait inventer un
  comportement (règle 6 de la mission).
- **BF-22/23 (seed, CI)** : absents du produit → rien à modéliser.

### Diagrammes sans justification manquante

Aucun : chaque diagramme renvoie à des fichiers sources cités dans son
README ; les 3 diagrammes d'architecture (paquets, composants,
déploiement) sont adossés à l'arborescence et à `docker-compose.yml`.

---

## 4. Problèmes résiduels (non bloquants)

1. **Frontend non implémenté** : plus gros écart spec/code ; assumé et
   signalé partout — mais le « produit » n'est pas utilisable en l'état.
2. **CI et seed absents** : spécifiés §11, non livrés — à clarifier avec
   le PO (volonté ou oubli ?).
3. **Pas de rate limiting / JWT non révocable** : hors spec, signalé en
   §6.4 — limite assumée.
4. **`test_health.py` instancie `TestClient` au niveau module** : fragilité
   mineure déjà documentée en §7.5.
5. **Liste des dépenses sans pagination** : acceptable colocation,
   documenté.
6. **Atomicité inter-requêtes** : un règlement PENDING créé puis le
   payeur qui change d'avis → cancel explicite requis ; pas de TTL —
   limite produit, non documentée comme telle mais cohérente avec SPEC.

---

## 5. Verdict

# ✅ ACCEPTÉ AVEC RÉSERVES

**Justification :**

- **Documentation** : conforme dans son ensemble ; chaque affirmation
  factuelle recoupée avec le code ; distinctions spécifié/implémenté
  systématiques et honnêtes.
- **UML** : 20/20 diagrammes syntaxiquement valides (rendu réel), notation
  UML correcte après correction de 5 défauts réels ; cohérence métier et
  architecturale vérifiée ; aucune relation inventée ; frontend/CI/seed
  honnêtement marqués non implémentés.
- **Traçabilité** : matrice complète ; seuls les éléments réellement
  absents du code (frontend, seed, CI) sont sans diagramme — justifié.

**Réserves (assumées, non corrigeables dans ce livrable) :**

1. Le frontend SPEC §9 reste à implémenter : toute la couche de
   présentation et ses tests sont absents.
2. Seed et CI spécifiés mais absents — décision PO requise.
3. Les tests n'ont pas été **exécutés** dans le cadre de cet audit
   (environnement non monté) ; la conformité repose sur `AUDIT_NOTES.md`
   et la lecture du code — à revérifier en lançant la commande §7.6
   d'`07-tests-validation.md` avant soutenance.
4. Relecture visuelle fine des SVG (graphiques denses : DCU, classes
   conception) recommandée avant projection.
