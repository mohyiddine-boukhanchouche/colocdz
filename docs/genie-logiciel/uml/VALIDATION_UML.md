# Validation UML — ColocDZ

Date : 2026-12-30 · Branche : `docs/genie-logiciel`

## Liste des diagrammes et objectifs

| # | Fichier | Objectif | Exigences couvertes |
|---|---|---|---|
| 1 | `use-case/dcu-systeme.puml` | Acteurs, frontière, 19 UC + includes/extends | BF-01→18 |
| 2 | `class/class-analysis.puml` | Modèle métier (quoi) : 9 classes + notes | BF-04→18, BNF-03 |
| 3 | `class/class-conception.puml` | Classes techniques + dépendances réelles | BNF-16, toute l'archi |
| 4 | `sequence/01-inscription-authentification.puml` | Register/login/me, JWT, anti-énumération | BF-01→03 |
| 5 | `sequence/02-groupe-membres.puml` | Groupe, ajout/réactivation, retrait (verrou+soldes) | BF-04→08 |
| 6 | `sequence/03-depense-partage-egal.puml` | Dépense equal : 5 étapes, DZD | BF-09, BNF-03 |
| 7 | `sequence/04-depense-partage-personnalise.puml` | Dépense custom : somme exacte + allocate | BF-09 |
| 8 | `sequence/05-taux-change-frankfurter.puml` | Taux : DZD, cache, HTTP, 503 | BF-10, BNF-18 |
| 9 | `sequence/06-soldes-suggestions.puml` | balances, suggested, liste règlements | BF-13, BF-14 |
| 10 | `sequence/07-creation-reglement.puml` | POST /settlements + limite 409 | BF-16 |
| 11 | `sequence/08-confirmation-annulation-reglement.puml` | confirm/cancel, 403 avant 409 | BF-17, BF-18 |
| 12 | `activity/creation-depense.puml` | Flux dépense avec toutes les erreurs | BF-09/10 |
| 13 | `activity/calcul-des-parts.puml` | Fork equal/custom, invariants de somme | BNF-01/03 |
| 14 | `activity/calcul-des-soldes.puml` | paid−owed+sent−received, COMPLETED seuls | BF-13 |
| 15 | `activity/simplification-detttes.puml` | Boucle glouton ≤ n−1, non minimal | BF-14 |
| 16 | `activity/cycle-reglement.puml` | Création PENDING + confirm/cancel | BF-16→18 |
| 17 | `state/cycle-vie-reglement.puml` | PENDING→COMPLETED/CANCELLED strict | BF-17, BF-18 |
| 18 | `package/packages-backend.puml` | Packages + dépendances d'import | BNF-16 |
| 19 | `component/composants.puml` | Composants logiques + interfaces | toute l'archi |
| 20 | `deployment/deploiement.puml` | Environnement de dev documenté | BNF-21, SPEC §1 |

## Sources utilisées

`docs/SPEC.md` (§2–§10), `docs/GL_AUDIT_REPORT.md`,
`docs/genie-logiciel/01→07`, `docs/AUDIT_NOTES.md`,
`backend/app/**` (routes, services, repositories, domain, models,
schemas, clients, core, alembic), `frontend/src/App.jsx`,
`docker-compose.yml`, `.env.example`.

## Vérifications effectuées

1. **Syntaxe PlantUML** : rendu de tous les `.puml` avec
   `java -jar plantuml-asl-1.2026.10.jar -Playout=smetana -tsvg`.
   Itérations : ~15 erreurs de syntaxe détectées et corrigées
   (notes `bottom of` invalides en séquence/activité, `\n` multi-lignes
   dans messages, classes à nom composé, packages sans alias,
   `provided/required interface` non supporté, `entry /` en état).
   **Résultat final : 20/20 diagrammes rendus sans erreur**
   (20 fichiers `.svg` générés à côté des sources).
2. **Cohérence avec le code** : chaque relation/acte est adossé à un
   fichier cité dans les README de dossier ; les noms reprennent les
   symboles réels (`compute_balances`, `get_for_update`,
   `populate_existing`, `PENDING/COMPLETED/CANCELLED`).
3. **Cohérence avec la documentation** : statuts spécifié/implémenté
   respectés (frontend marqué « prévu, non implémenté » ; CI/seed
   absents non représentés).
4. **Absence de contradictions** : machine à états limitée aux deux
   transitions SPEC §5 ; aucune transition inventée ; soldes = DZD
   seuls ; COMPLETED seuls dans les soldes.

## Corrections de l'audit final (mission 4)

Relecture indépendante des sources (`backend/app/**`) a détecté et corrigé :

1. `package/packages-backend.puml` : flèche `clients → core` **erronée**
   (`frankfurter.py` n'importe aucun package `app.*`) → remplacée par un
   commentaire ; README du dossier mis à jour.
2. `component/composants.puml` : `CORE` ne fournit pas « utilisateur
   courant JWT » — `get_current_user` vit dans `api/deps.py` (composant API,
   adossé à `auth_service` + `core/security`) → `API` fournit désormais
   l'interface USR ; `CORE` fournit DBI et CFG.
3. `use-case/dcu-systeme.puml` : auto-`<<extend>>` de `uc_rate` et
   `<<include>>` « suggestions → soldes » supprimés (modélisation
   invalide / injustifiée) ; remplacés par `<<extend>>` vers Frankfurter
   et des notes documentant les alternatives d'erreur.
4. `class/class-analysis.puml` : cardinalité `Utilisateur → Adhesion`
   corrigée `1..*` → `0..*` (un utilisateur peut n'avoir aucun groupe).
5. `sequence/05` : note « commit uniquement si taux inséré » corrigée —
   `get_rate_for_api` commit systématiquement (no-op sur cache hit).

SVG régénérés après correction ; aucune régression de rendu.

## Écarts et limites connus

- **Frontend** : aucune page n'existe ; les interfaces SPA sont
  « prévues » (SPEC §9), pas observées dans le code.
- **CI / seed** : spécifiés (SPEC §11) mais absents — non modélisés.
- **Cycle de vie GroupMember** : documenté textuellement
  (`05-analyse-metier.md`), non diagrammé (hors demande explicite).
- **Exceptions métier** : citées dans les flux mais pas toutes
  classées en diagramme de classes.
- **Lisibilité** : `class-conception` et `dcu-systeme` sont denses ;
  les SVG vectoriels restent lisibles en zoom, une version orale
  peut les présenter par package/couloir.
- **Validation visuelle** : les SVG ont été générés sans erreur ; la
  relecture visuelle fine (espacements, chevauchements) est à faire
  par l'enseignant/étudiant sur les rendus — PlantUML/smetana peut
  produire des layouts denses sur les gros graphes.
- **`note bottom of`** : non supporté en séquence/activité dans cette
  version ; remplacé par `note over` / `legend` (documenté).
