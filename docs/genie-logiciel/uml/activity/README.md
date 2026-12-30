# Diagrammes d'activité — ColocDZ

## Fichiers

| Fichier | Rendu | Processus |
|---|---|---|
| `creation-depense.puml` | `activity-creation-depense.svg` | Création d'une dépense (UC-08) |
| `calcul-des-parts.puml` | `activity-calcul-parts.svg` | Calcul des parts égal/custom |
| `calcul-des-soldes.puml` | `activity-soldes.svg` | Calcul des soldes (UC-11) |
| `simplification-detttes.puml` | `activity-detttes.svg` | simplify_debts glouton (UC-12) |
| `cycle-reglement.puml` | `activity-reglement.svg` | Création + cycle de vie règlement (UC-14→16) |

## Objectif et éléments

- `creation-depense` : flux complet avec **toutes les branches d'erreur**
  (401/403/404/422/503), le point clé étant la résolution du taux **avant**
  le verrou `FOR UPDATE` (SPEC §6).
- `calcul-des-parts` : fork join — `share_original` et `share_dzd`
  calculés en parallèle logique ; `equal` → `split_equal`,
  `custom` → saisie client + `allocate`.
- `calcul-des-soldes` : accumulation `paid − owed + sent − received`
  (COMPLETED seuls), invariant Σ=0.
- `simplification-detttes` : boucle `while` glouton, ≤ n−1 transferts,
  **non minimal** (T9).
- `cycle-reglement` : création PENDING + limite, puis confirmation
  (destinataire) ou annulation (parties) avec gardes 403/409.

## Références fichiers

`app/services/expense_service.py::create_expense`,
`app/services/settlement_service.py`, `app/domain/{splits,currency,
balances}.py`, `app/schemas/expense.py`, `docs/SPEC.md` §3, §5, §6.

## Traçabilité

| Activité | Exigence | Tests |
|---|---|---|
| création dépense | BF-09/10 | `test_expenses.py` |
| calcul parts | BNF-01/03 | `test_domain.py` T1/T2/T6/T7 |
| soldes | BF-13 | `test_domain.py` T3/T8 + propriété |
| dettes | BF-14 | `test_domain.py` T4/T5/T9 |
| règlement | BF-16→18 | `test_settlements.py` |

## Limites

- Les notes explicatives sont en `legend` (les diagrammes d'activité
  PlantUML ne supportent pas `note` dans ce format).
- Les branches 500 (erreurs non gérées) ne sont pas modélisées :
  hors contrat API.
