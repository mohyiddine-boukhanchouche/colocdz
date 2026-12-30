# Audit académique final — Dossier Génie Logiciel ColocDZ

Date : 2026-12-30 · Branche : `docs/genie-logiciel`
Référentiel : les 8 cours du module (PDF extraits et analysés) :

1. `Cours 1 - Méthodologies` (SDLC, cascade, incrémental, itératif,
   spirale, UP)
2. `Cours 2 - Introduction à UML` (DCU, DSQ, AD, DET, classes)
3. `Cours 3 - Expression des Besoins` (types de besoins, acteurs,
   modèle de CU, **MoSCoW**, include/extend)
4. `Cours 4 - Analyse comportementale` (DSQ : lignes de vie/messages/
   fragments ; AD : nœuds/flux/fork ; DET : états/transitions)
5. `Cours 5 - Analyse` (règles du modèle d'analyse, multiplicités,
   associations, classes d'association, stéréotypes UP)
6. `Cours 6 - Architecture` (vues, composants/interfaces fournies-
   requises, déploiement)
7. `Cours 7 - Conception` (classes de conception, packages, principes
   SRP/SoC/encapsulation/DbC/LoD/DIP/OCP)
8. `Cours 8 - Tests` (processus, boîte noire/blanche, types de tests)

Périmètre audité : `docs/genie-logiciel/**` (8 documents + `uml/` :
20 sources `.puml`, 20 SVG, 9 README) croisés avec `docs/SPEC.md`,
`backend/app/**`, `frontend/src/**`, Git.

---

## 1. Évaluation cours par cours

### Cours 1 — Méthodologies : COUVERT (une précision à ajouter)

- **Notions du cours** : cycle de vie SDLC, modèle en cascade,
  incrémental, itératif, spirale, UP (incrémental + itératif, piloté par
  les cas d'utilisation).
- **Documenté** : `02-methodologie.md` présente une « démarche
  incrémentale et itérative articulée en phases » avec preuves Git
  (PR #1–#6) et AUDIT_NOTES — conforme au modèle incrémental du cours.
- **Écart** : le modèle n'est pas **nommé** (« modèle incrémental,
  apparenté UP »). Un enseignant peut demander « quelle méthodologie ? » —
  la réponse existe mais n'utilise pas le vocabulaire du cours.
- **Amélioration** : une phrase dans `02-methodologie.md` §2.1 nommant
  le modèle (« modèle incrémental, proche de l'UP par ses phases
  expression des besoins → analyse → conception → implémentation →
  tests »).

### Cours 2 — Introduction à UML : COUVERT

- **Notions** : DCU, DSQ, AD, DET, classes — tous produits.
- En plus : packages, composants, déploiement (couverts par cours 6/7) —
  justifiés par l'architecture réelle, pas du remplissage.

### Cours 3 — Expression des besoins : COUVERT AVEC ÉCART DE TERMINOLOGIE

- **Notions** : besoins fonctionnels/non fonctionnels, acteurs
  principaux/secondaires, généralisation, modèle de CU (ID, acteurs,
  préconditions, scénario nominal, alternatifs), INCLUDE = factorisation
  (pas une option), EXTEND = comportement non systématique.
- **Documenté** : `03-expression-des-besoins.md` (23 BF + 22 BNF avec
  statut/origine — plus riche que le modèle du cours) ;
  `04-specifications-fonctionnelles.md` (18 UC détaillés : préconditions,
  déclencheur, nominal, alternatifs, exceptions HTTP, postconditions,
  règles, fichiers, tests) ; DCU corrigé en mission 4 (include = auth
  JWT, extend = appel FX optionnel — conforme aux définitions du cours).
- **Écart** : les priorités utilisent **Haute/Moyenne/Basse** alors que
  le cours enseigne **MoSCoW** (Must/Should/Could/Want) et un tableau
  enrichi (État, Criticism, Effort, Stabilité, Cible).
- **Amélioration** : ajouter une correspondance MoSCoW en regard des
  priorités (Haute≈Must, Moyenne≈Should, Basse≈Could) — 3 lignes
  suffisent ; le statut « Implémenté/Testé/Non implémenté » couvre déjà
  la colonne « État » du cours.

### Cours 4 — Analyse comportementale : PLEINEMENT COUVERT

- **Notions** : DSQ (lignes de vie, messages, fragments alt/opt/loop),
  AD (nœud initial/final, flux de contrôle, fork, décisions, bulles
  d'exception implicites), DET (états, transitions, événements).
- **Documenté** : 8 séquences avec fragments `alt`/`opt`/`loop`
  fidèles au code (y compris l'ordre 403 avant 409 et la relecture
  post-verrou) ; 5 diagrammes d'activité avec décisions et fork
  equal/custom ; 1 machine à états strictement conforme à SPEC §5.
- **Points forts** : les scénarios choisis sont les plus complexes du
  système (concurrence, FX, machine à états) — pas des cas triviaux.

### Cours 5 — Analyse : COUVERT (stéréotypes UP optionnels)

- **Notions** : règles du modèle d'analyse (concepts métier, langage
  métier, simplicité), classes/attributs, multiplicités, associations
  (nom, rôle, réflexives), classes d'association, stéréotypes UP
  («entity»/«control»/«boundary»).
- **Documenté** : `class-analysis.puml` respecte les 3 règles (noms
  métier : Adhesion, PartDepense, Reglement ; Solde/TransfertSuggere
  marqués dérivés) ; multiplicités vérifiées et corrigées en mission 4
  (`Adhesion : 0..*`). `Adhesion` joue le rôle d'une **classe
  d'association** (attributs propres + unicité) — pourrait être nommé
  comme tel oralement.
- **Écart** : pas de stéréotypes «entity» sur les classes métier —
  **optionnel**, la doc l'explique déjà textuellement ; à mentionner
  oralement si demandé.

### Cours 6 — Architecture : COUVERT

- **Notions** : vues architecturales, composants avec interfaces
  fournies/requises, diagramme de déploiement (nœuds, artefacts).
- **Documenté** : `composants.puml` (interfaces modélisées par éléments
  `interface` — limitation PlantUML `provided/required` documentée dans
  le README) ; `deploiement.puml` strictement « développement local »
  (honnêteté : pas de production fictive) ; `06-architecture-logicielle.md`
  (couches, DAG, transactions, verrous).
- **Écart** : le style architectural n'est pas nommé (« monolithe
  modulaire en couches ») — une formule à ajouter oralement ou en une
  ligne dans `06`.

### Cours 7 — Conception : COUVERT (principes non explicités)

- **Notions** : classes de conception (métier + techniques), packages
  (« diviser le système en sections »), réutilisation des diagrammes
  dynamiques avec plus d'éléments, principes SRP/SoC/encapsulation/
  DbC/LoD/DIP/OCP.
- **Documenté** : `class-conception.puml` (classes réelles + opérations +
  dépendances `<<use>>` vérifiées), `packages-backend.puml` (découpage
  = les packages `app/*`), les séquences servent aussi de vues de
  conception.
- **Écart** : les principes de conception ne sont pas **mappés**
  explicitement. Correspondance évidente : couches = SoC, `domain` =
  SRP/DbC (pré/postconditions implicites), repositories = encapsulation,
  services→repositories = DIP.
- **Amélioration** : petit tableau de correspondance dans `06` ou
  `FINAL_REVIEW` — non bloquant.

### Cours 8 — Tests : COUVERT (taxonomie boîte noire/blanche à expliciter)

- **Notions** : processus de test, tests boîte noire (fonctionnels,
  système, acceptation) vs boîte blanche (unitaires, structurels),
  tests unitaires/intégration/fonctionnels/système.
- **Documenté** : `07-tests-validation.md` couvre les catégories réelles
  (domaine pur, API sur vraie PG, concurrence, non-fuite) + angles morts.
- **Écart** : la taxonomie du cours n'est pas utilisée. Correspondance :
  `test_domain.py` = **unitaires, boîte blanche** ; `test_*.py` API =
  **fonctionnels/intégration, boîte noire** (testent la spec de
  l'extérieur) ; tests de concurrence = **non fonctionnels**.
- **Amélioration** : une ligne de correspondance dans `07` §7.3 —
  non bloquant.

---

## 2. Tableau de couverture pédagogique

| Cours | Notion clé | Document | Diagramme | Statut |
|---|---|---|---|---|
| 1 | SDLC / incrémental | `02-methodologie.md` | — | ✅ (nommer le modèle) |
| 1 | Phases expression→tests | `01→07` + `uml/` | tous | ✅ |
| 2 | DCU | `04`, `use-case/` | `dcu-systeme` | ✅ |
| 2 | DSQ/AD/DET/classes | `04`, `05`, `07` | seq×8, act×5, state, class×2 | ✅ |
| 3 | Besoins F/NF | `03` | — | ✅ |
| 3 | Acteurs + CU | `04` | `dcu-systeme` | ✅ |
| 3 | MoSCoW | `03` (Haute/Moyenne/Basse) | — | ⚠️ terminologie |
| 3 | include/extend | `use-case/README` | `dcu-systeme` | ✅ (corrigé M4) |
| 4 | Lignes de vie/messages/fragments | seq README | seq×8 | ✅ |
| 4 | Activités fork/décisions | `05` | act×5 | ✅ |
| 4 | États/transitions | `05` | `state-reglement` | ✅ |
| 5 | Classes d'analyse | `05-analyse-metier` | `class-analysis` | ✅ |
| 5 | Multiplicités/associations | `05` | `class-analysis` | ✅ |
| 5 | Stéréotypes UP | — | — | ⚠️ optionnel |
| 6 | Composants/interfaces | `06` | `composants` | ✅ |
| 6 | Déploiement | `06` §6.6 | `deploiement` | ✅ (dev only) |
| 7 | Classes de conception | `06` | `class-conception` | ✅ |
| 7 | Packages | `06` §6.2 | `packages-backend` | ✅ |
| 7 | Principes (SRP/SoC/…) | — | — | ⚠️ à mapper |
| 8 | Types de tests | `07` | — | ✅ (taxonomie à expliciter) |
| 8 | Boîte noire/blanche | `07` | — | ⚠️ terminologie |

Légende : ✅ couvert · ⚠️ écart mineur de forme (pas de fond).

---

## 3. Erreurs et incohérences

**Aucune erreur factuelle résiduelle** : les 5 défauts UML trouvés en
mission 4 ont été corrigés, les SVG régénérés (20/20 sans erreur), la
correspondance documents↔code↔tests vérifiée en mission 4.

Écarts **pédagogiques** (terminologie, pas exactitude) :

| # | Écart | Cours | Gravité |
|---|---|---|---|
| P1 | Priorités « Haute/Moyenne/Basse » au lieu de MoSCoW | 3 | Faible — justifiable, mais le vocabulaire du cours est attendu |
| P2 | Modèle incrémental non nommé explicitement | 1 | Faible |
| P3 | Taxonomie tests (boîte noire/blanche, unitaire/intégration/fonctionnel) non utilisée | 8 | Faible |
| P4 | Principes de conception (SRP/SoC/DbC…) non mappés | 7 | Faible |
| P5 | Stéréotypes «entity» UP absents du diagramme d'analyse | 5 | Très faible (optionnel) |
| P6 | Style architectural non nommé (« monolithe modulaire en couches ») | 6 | Très faible |

**Limites produit (pas des défauts documentaires)** : frontend non
implémenté, seed/CI absents, tests non exécutés lors de l'audit —
tout est honnêtement signalé dans les documents.

---

## 4. Améliorations prioritaires

Par ordre d'impact pour la soutenance (toutes en une ligne à quelques
lignes, aucune réécriture nécessaire) :

1. **P1 — MoSCoW** : ajouter en `03-expression-des-besoins.md` une
   correspondance « Haute = Must, Moyenne = Should, Basse = Could ».
   *Priorité haute* : c'est LE vocabulaire attendu du cours 3.
2. **P3 — Taxonomie tests** : une phrase dans `07` §7.3 : « les tests
   domaine sont des unitaires boîte blanche ; les tests API sont des
   fonctionnels/intégration boîte noire ; la concurrence couvre le
   non-fonctionnel ».
3. **P2 — Nommer le modèle** : « modèle incrémental (proche UP) » dans
   `02-methodologie.md` §2.1.
4. **P6 — Nommer le style** : « monolithe modulaire en couches » dans
   `06-architecture-logicielle.md` §6.1.
5. **P4 — Mapping principes** : 4 lignes dans `06` ou `PRESENTATION.md`
   reliant couches↔SoC, domain↔SRP/DbC, repositories↔encapsulation.
6. **P5 — Stéréotypes** : optionnel ; si fait, `«entity»` sur les 8
   concepts métier de `class-analysis.puml` uniquement (rien d'autre).

Non recommandé : ajouter des diagrammes (cas d'utilisation frontend,
chaînes de déploiement production, diagramme de communication) —
non justifiés pédagogiquement ou non implémentés (règle : ne pas
représenter comme existant ce qui est seulement spécifié).

---

## 5. Questions difficiles possibles de l'enseignant

1. « Pourquoi `simplify_debts` n'est-il pas optimal ? Fallait-il
   implémenter l'optimal ? » → Non : la spec l'interdit explicitement ;
   le glouton est déterministe, auditable, ≤ n−1 ; l'optimal (appariement
   de chemins) est NP-difficile — hors périmètre assumé.
2. « Votre DCU mélange du spécifié et de l'implémenté, non ? » → Oui,
   volontairement : les UC backend sont implémentés, le frontend est
   marqué « prévu, non implémenté » en note — la frontière est honnête.
3. « Pourquoi un `include` vers l'authentification sur chaque UC ? » →
   factorisation : `get_current_user` est obligatoire sur chaque route
   protégée ; c'est exactement le sens du cours (« include n'est pas une
   option »).
4. « Où est le diagramme de classes du frontend ? » → Il n'existe pas
   de frontend implémenté ; en inventer un violerait la règle « ne pas
   représenter ce qui n'existe pas ».
5. « Pourquoi `Adhesion` est-elle une classe et pas un attribut ? » →
   classe d'association : attributs propres (`joined_at`, `left_at`),
   contrainte d'unicité, réversibilité — plus riche qu'un booléen.
6. « Que se passe-t-il si Frankfurter tombe pendant une création de
   dépense ? » → 503 explicite, transaction rollback, rien d'écrit ;
   le taux est résolu avant le verrou pour ne jamais bloquer le groupe.
7. « Prouve-moi que Σ soldes = 0 » → par construction : chaque dépense
   crédite `paid_by` de `amount_dzd` et débite chaque part de
   `share_dzd` avec Σ parts = amount_dzd ; chaque COMPLETED crédite
   `to` et débite `from` du même montant. Test de propriété seedé.
8. « Pourquoi `populate_existing` ? » → l'identity map peut servir un
   objet chargé avant l'attente du verrou ; après `FOR UPDATE` il faut
   l'état commité par la transaction concurrente.
9. « Avez-vous fait du TDD ? » → de fait : des commits `test:`
   précèdent les `feat:` (git log) ; pas de TDD strict formalisé —
   honnêteté assumée dans `02-methodologie.md` §2.7.
10. « Quels tests manquent ? » → frontend (aucun framework), e2e
    (exclu v1), charge/performance, suppression de groupe/compte
    (non implémenté), 500 simulés — listés en `07` §7.5.
11. « Le propriétaire est-il un rôle en base ? » → Non : `created_by`
    + appartenance active ; pas de table de rôles — simplicité assumée.
12. « Pourquoi pas de pagination ? » → échelle colocation (2–7
    personnes), SPEC muette ; limite documentée honnêtement.

---

## 6. Vérifications effectuées pour cet audit

- Extraction et lecture des 8 PDF de cours (~8 400 lignes de texte).
- Relecture des 8 documents `genie-logiciel/01→07` et des README `uml/`.
- Relecture des 20 sources `.puml` (déjà auditée en mission 4 :
  5 défauts corrigés).
- Vérification XML des 20 SVG (bien formés, contenu de labels présent) ;
  **contrôle visuel image non réalisable dans cet environnement** —
  relecture humaine des rendus recommandée avant projection.
- Croisement avec `docs/SPEC.md`, `backend/app/**`, `frontend/src/**`,
  `git log` (PR #1–#6).

---

## 7. Verdict académique final

# ✅ PRÊT AVEC RÉSERVES

**Justification :**

- **Couverture** : les 8 cours sont couverts sur le fond — chaque
  notion pertinente pour ColocDZ est documentée et, quand elle s'y
  prête, diagrammée. Aucune notion n'a été appliquée artificiellement
  (pas de diagramme de communication, pas de deployment production,
  pas de frontend fictif).
- **Exactitude** : zéro erreur factuelle résiduelle connue ; les écarts
  restants sont **terminologiques** (MoSCoW, taxonomie tests, nommage
  du modèle/style) — corrigeables en quelques lignes, listés §4.
- **Défendabilité** : chaque choix est justifié par le code ou la spec ;
  les limites (frontend absent, CI/seed manquants, glouton non minimal)
  sont signalées honnêtement — c'est précisément ce qu'un enseignant
  valorise.

**Réserves :**

1. Appliquer les 6 améliorations §4 (priorité à P1 MoSCoW, P3 taxonomie
   tests) avant soutenance — effort ≈ 15 minutes.
2. Contrôle visuel humain des SVG les plus denses (DCU, classes
   conception) — non réalisable ici.
3. Exécuter la suite de checks (§7.6 de `07-tests-validation.md`)
   avant de citer des résultats de tests oraux.
