# Diagrammes de séquence — ColocDZ

## Fichiers

| Fichier | Rendu | Scénario | UC |
|---|---|---|---|
| `01-inscription-authentification.puml` | `seq-inscription.svg` | Register → Login → /users/me | UC-01→03 |
| `02-groupe-membres.puml` | `seq-groupe-membres.svg` | Création groupe, ajout (réactivation), retrait (soldes+PENDING) | UC-04, 06, 07 |
| `03-depense-partage-egal.puml` | `seq-depense-egale.svg` | Dépense equal DZD, 5 étapes | UC-08 |
| `04-depense-partage-personnalise.puml` | `seq-depense-custom.svg` | Dépense custom, validation somme, allocate | UC-08 |
| `05-taux-change-frankfurter.puml` | `seq-taux-change.svg` | Résolution taux : DZD, cache, HTTP, 503 | UC-17, UC-08 étape 2 |
| `06-soldes-suggestions.puml` | `seq-soldes-suggestions.svg` | balances, suggested, liste règlements | UC-11→13 |
| `07-creation-reglement.puml` | `seq-reglement.svg` | POST /settlements + limite | UC-14 |
| `08-confirmation-annulation-reglement.puml` | `seq-confirmation-annulation.svg` | confirm (destinataire) / cancel (parties) | UC-15, UC-16 |

## Notes de modélisation

- Le participant « Frontend SPA » est marqué **prévu, non implémenté** :
  les flux démarrent côté client HTTP (TestClient en test, futur frontend
  en SPEC §9).
- Fragments `alt`/`opt`/`loop` utilisés pour les branches métier
  (erreurs 401/403/404/409/422/503, cache hit/miss, statuts).
- Le verrou `SELECT ... FOR UPDATE` sur `groups` et les relectures
  `populate_existing=True` sont explicites (SPEC §6).
- Les appels domaine purs (`compute_balances`, `simplify_debts`,
  `split_equal`, `allocate`, `convert`) sont des participants « Domain ».

## Références fichiers

`backend/app/api/routes/{auth,users,groups,expenses,settlements,currencies}.py`,
`backend/app/services/{auth,group,expense,currency,balance,settlement}_service.py`,
`backend/app/repositories/*.py`, `backend/app/domain/*.py`,
`backend/app/clients/frankfurter.py`, `docs/SPEC.md` §5–§7.

## Traçabilité (tests confirmant les flux)

| Scénario | Tests |
|---|---|
| 01 Auth | `test_auth.py` (401/409/422, tokens) |
| 02 Groupes/membres | `test_groups.py` (17 tests) |
| 03/04 Dépenses | `test_expenses.py` (T6/T7, ~30 tests) |
| 05 Taux | `test_expenses.py` (cache/503), `test_frankfurter.py` |
| 06 Soldes | `test_settlements.py` T3, `test_domain.py` |
| 07/08 Règlements | `test_settlements.py` (T8, limites, concurrence) |

## Limites

- Les diagrammes 03/04 utilisent DZD (pas d'appel FX) pour rester
  lisibles ; le flux FX complet est dans le diagramme 05.
- Le retry/timeout HTTP est résumé ; pas de représentation du pooling
  SQLAlchemy (détail d'implémentation).
