# Diagrammes de classes — ColocDZ

## Fichiers

- `class-analysis.puml` → `class-analysis.svg` : **modèle d'analyse** (domaine métier).
- `class-conception.puml` → `class-conception.svg` : **modèle de conception** (classes techniques).

## class-analysis — QUOI

Concepts métier : `Utilisateur`, `Groupe`, `Adhesion`, `Depense`,
`PartDepense`, `TauxChange`, `Reglement`, `Solde` (dérivé),
`TransfertSuggere` (dérivé).

- Associations avec multiplicités issues du schéma réel
  (`models/*.py`, migration Alembic).
- Composition justifiée : `Groupe` ⊕ `Adhesion`, `Depense` ⊕
  `PartDepense` (parts sans existence propre).
- `Solde` et `TransfertSuggere` stéréotypés « valeur calculée » :
  jamais persistés (source : `domain/balances.py`, SPEC §3.4–3.5).
- Attributs limités au métier : pas de `hashed_password`, pas d'ids
  techniques, pas de colonnes SQL.

## class-conception — COMMENT

Classes techniques réelles des packages `api`, `services`, `domain`,
`repositories`, `models`, `clients`, `core`, `schemas`, avec leurs
opérations et dépendances `<<use>>`.

- Distinction métier/technique : `domain/` (records `ExpenseRecord`,
  `SettlementRecord`, fonctions pures) vs `models/` (ORM) vs
  `schemas/` (DTO Pydantic).
- Relations d'agrégation ORM (`Expense` ⊕ `ExpenseShare`,
  `Group` ⊕ `GroupMember`) et FK (`Settlement` → 2 `User`).
- Notes : domaine sans dépendance sortante ; services = seule couche
  `commit()` ; repositories `flush()` only + verrou `FOR UPDATE`.

## Références fichiers

`backend/app/models/*.py`, `backend/app/domain/*.py`,
`backend/app/services/*.py`, `backend/app/repositories/*.py`,
`backend/app/schemas/*.py`, `docs/SPEC.md` §2–§3, `docs/GL_AUDIT_REPORT.md` §10.

## Traçabilité

| Concept | Exigence | Test |
|---|---|---|
| Adhesion (left_at) | BF-07/08 | `test_groups.py` |
| PartDepense | BF-09, BNF-03 | `test_domain.py` T1/T6/T7 |
| TauxChange | BF-10 | `test_expenses.py` (cache) |
| Reglement + états | BF-16→18 | `test_settlements.py` |
| Solde | BF-13 | `test_domain.py` T3/T8, propriété |
| TransfertSuggere | BF-14 | `test_domain.py` T4/T5/T9 |

## Limites

- `class-conception` est dense (tous les packages) ; pour une lecture
  orale, le presenter par package ou utiliser le SVG vectoriel.
- Les exceptions métier (par service) ne sont pas toutes classées —
  elles sont citées dans les séquences et le code.
- `GroupMember` est modélisé comme classe d'association porteuse
  (attributs `joined_at`/`left_at`), pas comme classe d'analyse séparée
  dans le DCU.
