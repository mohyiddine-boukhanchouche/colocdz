# Modélisation UML — ColocDZ

Diagrammes UML de ColocDZ pour le module de Génie Logiciel.
Sources : `docs/SPEC.md`, `docs/GL_AUDIT_REPORT.md`,
`docs/genie-logiciel/01→07`, et le code source réel (`backend/app/**`).

## Contenu

| Dossier | Diagrammes | Type UML |
|---|---|---|
| `use-case/` | `dcu-systeme.puml` | Cas d'utilisation |
| `class/` | `class-analysis.puml`, `class-conception.puml` | Classes (analyse / conception) |
| `sequence/` | 8 fichiers `.puml` | Séquences (8 scénarios) |
| `activity/` | 5 fichiers `.puml` | Activités (processus métier) |
| `state/` | `cycle-vie-reglement.puml` | États-transitions |
| `package/` | `packages-backend.puml` | Paquets |
| `component/` | `composants.puml` | Composants |
| `deployment/` | `deploiement.puml` | Déploiement |

Chaque dossier contient un `README.md` documentant ses diagrammes
(objectif, éléments, relations, références fichiers, limites,
traçabilité exigences ↔ tests). Les sources `.puml` et les rendus `.svg`
(sous le même nom que le `.puml`) sont stockés ensemble.

## Règles de modélisation appliquées

- **Analyse ≠ conception** : `class-analysis` = concepts métier (quoi) ;
  `class-conception` = classes techniques réelles (comment).
- **Statut honnête** : le frontend est « prévu, non implémenté » ;
  la CI et le seed absents ne sont pas représentés comme existants.
- **Pas de production fictive** : le déploiement montre l'environnement de
  développement documenté uniquement.
- Noms alignés sur le code (`ExpenseService`, `compute_balances`,
  `PENDING/COMPLETED/CANCELLED`…).

## Validation

Voir `VALIDATION_UML.md` : commande de rendu, erreurs corrigées,
limites connues.
