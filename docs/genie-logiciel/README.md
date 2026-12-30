# ColocDZ — Documentation Génie Logiciel

Documentation académique du projet **ColocDZ**, réalisée dans le cadre d'un
module universitaire de Génie Logiciel. Elle s'appuie sur :

- la spécification technique `docs/SPEC.md` (source de vérité fonctionnelle) ;
- l'audit du code `docs/GL_AUDIT_REPORT.md` (état réel d'implémentation) ;
- le journal de développement `docs/AUDIT_NOTES.md` ;
- le code source réel (`backend/`, `frontend/`, `docker-compose.yml`).

## Organisation

| Fichier | Contenu |
|---|---|
| `01-presentation.md` | Contexte, problématique, objectifs, solution, périmètre, limites |
| `02-methodologie.md` | Méthodologie de développement identifiable, phases, tests, CI |
| `03-expression-des-besoins.md` | Besoins fonctionnels et non fonctionnels, priorisés et tracés |
| `04-specifications-fonctionnelles.md` | Cas d'utilisation détaillés (scénarios, exceptions, règles) |
| `05-analyse-metier.md` | Domaine métier : entités, relations, règles de calcul |
| `06-architecture-logicielle.md` | Architecture implémentée, couches, communications, sécurité |
| `07-tests-validation.md` | Stratégie de test, catégories, scénarios de validation |
| `FINAL_REVIEW.md` | Audit final : vérifications, incohérences corrigées, traçabilité, verdict |
| `PRESENTATION.md` | Supports de soutenance : synthèse, diagrammes, choix, limites |
| `QUESTIONS_EXAMEN.md` | 30 questions d'examen probables avec réponses argumentées |
| `ACADEMIC_AUDIT.md` | Audit final vs les 8 cours : couverture, écarts, verdict |
| `uml/` | 20 diagrammes PlantUML (sources + SVG) et leur documentation |

## Conventions de lecture

- **Spécifié** : présent dans `docs/SPEC.md`.
- **Implémenté** : présent dans le code source.
- **Testé** : couvert par un test automatisé.
- Quand un besoin est spécifié mais non implémenté (notamment tout le frontend,
  le seed et la CI), cela est signalé explicitement.

## Documents associés

- `../SPEC.md` — spécification technique v1.
- `../GL_AUDIT_REPORT.md` — audit d'implémentation et matrice de traçabilité.
- `../AUDIT_NOTES.md` — journal de phases, chemins de requêtes, questions d'examen.
