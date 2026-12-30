# Diagramme de cas d'utilisation — ColocDZ

## Fichier

- Source : `dcu-systeme.puml`
- Rendu : `dcu-systeme.svg`

## Objectif

Présenter les acteurs, la frontière du système et les cas d'utilisation
de ColocDZ, avec les relations `<<include>>` et `<<extend>>` justifiées.

## Éléments représentés

- **Acteurs** : Visiteur (inscription, login, health), Utilisateur
  (toutes les fonctionnalités authentifiées), Propriétaire de groupe
  (généralisation d'Utilisateur : ajout/retrait membres, suppression de
  dépense), API Frankfurter (acteur secondaire : taux de change),
  Supervision (healthcheck).
- **Cas d'utilisation** : 19 UC backend + mention des UC frontend
  spécifiés mais non implémentés.

## Relations

- `<<include>>` : `S'authentifier (Bearer JWT)` inclus par tous les UC
  protégés — justifié par `api/deps.py::get_current_user` appliqué sur
  chaque route.
- `<<extend>>` : l'appel à Frankfurter (acteur secondaire) est un
  `extend` optionnel de « Créer une dépense » et « Consulter un taux »
  (uniquement si devise ≠ DZD et cache absent). Les erreurs HTTP
  (422/404/503) sont des **alternatives** des UC, documentées en notes —
  pas des cas d'utilisation (corrigé lors de l'audit final : auto-extend
  et include soldes→suggestions supprimés).

## Références fichiers

`docs/SPEC.md` §4–§5 ; `backend/app/api/routes/*.py` ;
`backend/app/api/deps.py` ; `backend/app/services/group_service.py`
(`require_active_member`, `require_group_owner`).

## Traçabilité

| UC | Exigence | Test |
|---|---|---|
| Inscription/login/profil | BF-01→03 | `test_auth.py` |
| Groupes | BF-04→05 | `test_groups.py` |
| Membres | BF-07→08 | `test_groups.py` |
| Dépenses | BF-09→12 | `test_expenses.py` |
| Soldes/suggestions | BF-13→14 | `test_settlements.py`, `test_domain.py` |
| Règlements | BF-16→18 | `test_settlements.py` |
| Taux/health | BF-15, BNF | `test_expenses.py`, `test_health.py` |

## Limites

- Les UC « frontend » (pages, wrapper API, formulaire custom — SPEC §9)
  sont mentionnés en note mais **non modélisés comme existants** : le
  frontend est un squelette.
- Les erreurs HTTP sont résumées en notes plutôt qu'en UC d'erreur
  séparés (choix de lisibilité).
